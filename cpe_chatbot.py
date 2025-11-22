import json
import os
import re
from difflib import get_close_matches
from datetime import datetime
import requests


# =============================================================================
# CPE CHATBOT CLASS
# =============================================================================
class CPEChatbot:
    def __init__(self):
        self.model_name = "llama2"
        self.conversation_history = []
        self.teachers_info = self.load_teachers_from_file("teachers_database.txt")
        self.teacher_schedules = self.load_schedules_from_file("teacher_schedules.txt")
        self.cache_file = "chat_cache.json"
        self.api_cache = self.load_cache()
        
        # Create name variations for better matching
        self.name_variations = self.create_name_variations()
        
        # Print available schedules for debugging
        print("=== AVAILABLE SCHEDULES ===")
        for teacher_key in self.teacher_schedules.keys():
            teacher_name = self.teachers_info.get(teacher_key, {}).get('name', 'Unknown')
            print(f"✅ {teacher_name} - {teacher_key}")
        print("===========================")
    
    # =========================================================================
    # INITIALIZATION AND DATA LOADING METHODS
    # =========================================================================
    def create_name_variations(self):
        """Create common name variations for better matching"""
        variations = {}
        for key, info in self.teachers_info.items():
            full_name = info['name']
            # Remove titles and create variations
            name_parts = full_name.lower().replace('prof.', '').replace('professor', '').strip()
            parts = name_parts.split()
            last_name = parts[-1] if parts else ""
            first_name = parts[0] if parts else ""
            
            variations[key] = {
                'full_name': full_name.lower(),
                'last_name': last_name,
                'first_name': first_name,
                'simple_name': ' '.join(parts[:2]),  # First name + last name
                'common_variations': [
                    f"sir {last_name}",
                    f"professor {last_name}",
                    f"prof {last_name}",
                    f"mr {last_name}",
                    f"dr {last_name}",
                    f"ma'am {last_name}",
                    f"maam {last_name}",
                    f"miss {last_name}",
                    f"ms {last_name}",
                    f"ma'am {first_name}",
                    f"maam {first_name}",
                    f"miss {first_name}",
                    f"ms {first_name}",
                    f"sir {first_name}",
                    f"prof {first_name}",
                    last_name,  # Just last name
                    first_name,  # Just first name
                ]
            }
        return variations

    def load_teachers_from_file(self, filename):
        """Load teacher information from text file"""
        teachers = {}
        try:
            if os.path.exists(filename):
                with open(filename, "r", encoding="utf-8") as file:
                    for line in file:
                        line = line.strip()
                        if line and "|" in line:
                            parts = line.split("|")
                            if len(parts) >= 4:
                                key = parts[0].strip().lower()
                                teachers[key] = {
                                    "name": parts[1].strip(),
                                    "subject": parts[2].strip(),
                                    "office": parts[3].strip()
                                }
                print(f"✅ Loaded {len(teachers)} teachers from {filename}")
            else:
                print(f"❌ File {filename} not found, using empty database")
        except Exception as e:
            print(f"❌ Error loading teachers from {filename}: {e}")
        return teachers

    def load_schedules_from_file(self, filename):
        """Load teacher schedules from text file"""
        schedules = {}
        try:
            if os.path.exists(filename):
                with open(filename, "r", encoding="utf-8") as file:
                    content = file.read().strip()
                
                # Split by teacher entries (each teacher starts with "prof")
                entries = re.split(r'\n(?=prof\s)', content)
                
                for entry in entries:
                    if entry.strip():
                        # Split by first | to separate teacher key from schedule
                        if '|' in entry:
                            parts = entry.split('|', 1)
                            if len(parts) == 2:
                                teacher_key = parts[0].strip().lower()
                                schedule_content = parts[1].strip()
                                schedules[teacher_key] = {
                                    "schedule": schedule_content
                                }
                
                print(f"✅ Loaded {len(schedules)} schedules from {filename}")
            else:
                print(f"❌ File {filename} not found, using empty schedules")
        except Exception as e:
            print(f"❌ Error loading schedules from {filename}: {e}")
        return schedules

    def load_cache(self):
        """Load chat cache from file"""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, Exception):
                return {}
        return {}

    def save_cache(self):
        """Save chat cache to file"""
        try:
            with open(self.cache_file, "w") as f:
                json.dump(self.api_cache, f, indent=2)
        except Exception as e:
            print(f"Error saving cache: {e}")

    # =========================================================================
    # NAME MATCHING AND SEARCH METHODS
    # =========================================================================
    def find_teacher_by_name(self, name_query):
        """Find teacher using flexible name matching"""
        name_lower = name_query.lower().strip()
        
        print(f"🔍 Searching for teacher: '{name_lower}'")
        
        # Direct key match
        if name_lower in self.teachers_info:
            print(f"✅ Direct match found: {name_lower}")
            return name_lower
        
        # Check name variations
        for key, variations in self.name_variations.items():
            # Check last name
            if variations['last_name'] and variations['last_name'] in name_lower:
                print(f"✅ Last name match: {variations['last_name']} -> {key}")
                return key
            
            # Check first name
            if variations['first_name'] and variations['first_name'] in name_lower:
                print(f"✅ First name match: {variations['first_name']} -> {key}")
                return key
            
            # Check common variations
            for variation in variations['common_variations']:
                if variation and variation in name_lower:
                    print(f"✅ Variation match: '{variation}' -> {key}")
                    return key
            
            # Check if query contains parts of the name
            name_parts = variations['simple_name'].split()
            if name_parts and all(part in name_lower for part in name_parts):
                print(f"✅ Simple name match: {variations['simple_name']} -> {key}")
                return key
        
        # Use fuzzy matching as fallback
        closest = get_close_matches(name_lower, self.teachers_info.keys(), n=1, cutoff=0.3)
        if closest:
            print(f"✅ Fuzzy match: {closest[0]}")
            return closest[0]
        
        print(f"❌ No match found for: {name_lower}")
        return None

    # =========================================================================
    # SCHEDULE PARSING AND ANALYSIS METHODS
    # =========================================================================
    def get_schedule_for_day_time(self, schedule_text, target_day, target_time):
        """Directly parse schedule to find activity at specific day and time"""
        # Normalize inputs
        target_day = target_day.upper()
        target_time = target_time.upper().replace(' ', '')
        
        # Find the target day section
        day_pattern = rf"\*\*{target_day}\*\*"
        day_match = re.search(day_pattern, schedule_text, re.IGNORECASE)
        
        if not day_match:
            return None, "Day not found in schedule"
        
        # Extract the day section
        day_start = day_match.start()
        next_day_match = re.search(r"\*\*[A-Z]+\*\*", schedule_text[day_start + 1:], re.IGNORECASE)
        
        if next_day_match:
            day_section = schedule_text[day_start:day_start + next_day_match.start() + 1]
        else:
            day_section = schedule_text[day_start:]
        
        # Look for exact time match first - FIXED PATTERN
        # Match time pattern like "7AM - 10AM PETE 2104"
        time_pattern = rf"{target_time}\s*-\s*\d{{1,2}}(?::\d{{2}})?\s*(?:[AP]{{2}})?\s*(.+)"
        time_match = re.search(time_pattern, day_section, re.IGNORECASE)
        
        if time_match:
            activity = time_match.group(1).strip()
            return activity, "Exact time match"
        
        # Look for time ranges that might include our target time
        all_time_pattern = r"(\d{1,2}(?::\d{2})?\s*(?:[AP]{{2}})?)\s*-\s*(\d{1,2}(?::\d{2})?\s*(?:[AP]{{2}})?)\s*(.+)"
        all_matches = re.findall(all_time_pattern, day_section, re.IGNORECASE)
        
        for start_time, end_time, activity in all_matches:
            start_clean = start_time.upper().replace(' ', '')
            
            # Simple time comparison (exact start time matching)
            if start_clean == target_time:
                return activity.strip(), "Start time match"
        
        # Check for "REST OF THE DAY" entries
        rest_pattern = r"REST OF THE DAY\s*(.+)"
        rest_match = re.search(rest_pattern, day_section, re.IGNORECASE)
        if rest_match:
            return rest_match.group(1).strip(), "Rest of day"
        
        return None, "No matching time found"

    def is_available_activity(self, activity):
        """Determine if an activity means the professor is available"""
        if not activity:
            return False
            
        activity_lower = activity.lower()
        
        # Activities that mean AVAILABLE (consultation)
        available_indicators = [
            'faculty room',
            'free',
            'no scheduled',
            'available'
        ]
        
        # Activities that mean NOT available (teaching/meetings)
        unavailable_indicators = [
            'cpe', 'ee', 'math', 'engg', 'lab', 'room', 'aeb', 'coe', 'cl3', 
            'rm', 'online', 'f2f', 'teaching', 'class', 'circuit', 'machine',
            'pet', 'comlab', 'crics', '2101', '2102', '2103', '2104', '2105',
            '3101', '3102', '3103', '3104', '3105', '413', '414', '416',
            'meeting', 'consultation by appointment', 'quasi', 'pure online'
        ]
        
        # First check for explicit available indicators
        for indicator in available_indicators:
            if indicator in activity_lower:
                return True
        
        # Then check for unavailable indicators
        for indicator in unavailable_indicators:
            if indicator in activity_lower:
                return False
        
        # Default to not available if we can't determine
        return False

    # =========================================================================
    # QUERY CLASSIFICATION AND PROCESSING METHODS
    # =========================================================================
    def classify_query(self, user_input):
        """Classify the type of query and extract parameters"""
        user_input_lower = user_input.lower()
        
        print(f"🎯 Classifying query: '{user_input_lower}'")
        
        # FIRST: Check if the word "schedule" appears anywhere in the query
        # and try to extract professor name from the entire query
        if "schedule" in user_input_lower:
            print("🔍 Detected 'schedule' in query - attempting to extract professor name")
            
            # Try to find a professor name anywhere in the query
            teacher_key = self.find_teacher_by_name(user_input)
            if teacher_key:
                print(f"✅ Found professor '{teacher_key}' in schedule query")
                return {
                    "type": "schedule",
                    "professor": teacher_key,
                    "time": None,
                    "day": None
                }
            
            # If no professor found with direct matching, try to extract name after "schedule"
            schedule_patterns = [
                r"schedule of\s+(.+)",
                r"schedule for\s+(.+)", 
                r"schedule\s+(.+)",
                r"show me the schedule of\s+(.+)",
                r"show me schedule of\s+(.+)",
                r"what is the schedule of\s+(.+)",
                r"get me the schedule of\s+(.+)",
                r"display the schedule of\s+(.+)",
                r"view the schedule of\s+(.+)",
                r"present the schedule of\s+(.+)"
            ]
            
            for pattern in schedule_patterns:
                match = re.search(pattern, user_input_lower)
                if match:
                    professor = match.group(1).strip() if match.group(1) else None
                    if professor:
                        teacher_key = self.find_teacher_by_name(professor)
                        if teacher_key:
                            print(f"✅ Extracted professor '{teacher_key}' from schedule pattern")
                            return {
                                "type": "schedule",
                                "professor": teacher_key,
                                "time": None,
                                "day": None
                            }
        
        # Enhanced patterns for different query types
        patterns = {
            # Schedule queries - EXPANDED AND IMPROVED PATTERNS
            'schedule': [
                # "what is the schedule of prof giovanni"
                r"what is the schedule of\s+(.+)",
                # "show me the schedule of prof giovanni"  
                r"show me the schedule of\s+(.+)",
                # "present the schedule of prof giovanni"
                r"present the schedule of\s+(.+)",
                # "get me the schedule of prof giovanni"
                r"get me the schedule of\s+(.+)",
                # "display the schedule of prof giovanni"
                r"display the schedule of\s+(.+)",
                # "view the schedule of prof giovanni"
                r"view the schedule of\s+(.+)",
                # "schedule of prof giovanni"
                r"schedule of\s+(.+)",
                # "prof giovanni schedule"
                r"(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)(?:\'s)?\s+schedule",
                # "schedule for prof giovanni"
                r"schedule for\s+(.+)",
                # Simple queries like "schedule prof giovanni"
                r"schedule\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+)",
                # "show me prof giovanni schedule"
                r"show me\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)(?:\'s)?\s+schedule",
            ],
            # Location at specific time
            'location_at_time': [
                r"where\s+(?:is|are)\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:[ap]m)?)(?:\s+on\s+(\w+))?",
                r"location\s+of\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:[ap]m)?)(?:\s+on\s+(\w+))?",
            ],
            # Office/faculty room location
            'office_location': [
                r"(?:office|faculty room|room)\s+(?:of|for)\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+)",
                r"(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)(?:\'s)?\s+(?:office|faculty room|room)",
            ],
            # Availability at specific time
            'availability': [
                r"(?:is|are)\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)\s+(?:free|available|busy)\s+(?:at|from)?\s*(\d{1,2}(?::\d{2})?\s*(?:[ap]m)?)(?:\s+on\s+(\w+))?",
                r"is\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+?)\s+available\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:[ap]m)?)(?:\s+on\s+(\w+))?",
            ],
            # Teacher information
            'teacher_info': [
                r"who\s+(?:is|are)\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+)",
                r"info\s+(?:about|on)\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+)",
                r"information\s+(?:about|on)\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+)",
                r"tell me about\s+(?:sir|prof\.?|professor|mr|dr|ma'am|maam|miss|ms)\s+([a-z\s'.]+)",
            ]
        }
        
        # Check schedule patterns FIRST (highest priority)
        schedule_patterns = patterns['schedule']
        for pattern in schedule_patterns:
            match = re.search(pattern, user_input_lower)
            if match:
                professor = match.group(1).strip() if match.group(1) else None
                if professor:
                    teacher_key = self.find_teacher_by_name(professor)
                    if teacher_key:
                        print(f"✅ Matched SCHEDULE pattern with professor: '{teacher_key}'")
                        return {
                            "type": "schedule",
                            "professor": teacher_key,
                            "time": None,
                            "day": None
                        }
        
        # Then check other pattern types
        other_query_types = ['location_at_time', 'availability', 'office_location', 'teacher_info']
        
        for query_type in other_query_types:
            type_patterns = patterns[query_type]
            for pattern in type_patterns:
                match = re.search(pattern, user_input_lower)
                if match:
                    professor = match.group(1).strip() if match.group(1) else None
                    
                    # Extract time and day for time-based queries
                    time_query = None
                    day_query = None
                    
                    if query_type in ['location_at_time', 'availability'] and len(match.groups()) >= 2:
                        time_query = match.group(2).strip() if match.group(2) else None
                        if len(match.groups()) >= 3:
                            day_query = match.group(3).strip() if match.group(3) else None
                    
                    if professor:
                        teacher_key = self.find_teacher_by_name(professor)
                        if teacher_key:
                            print(f"✅ Matched '{query_type}' pattern with professor: '{teacher_key}'")
                            return {
                                "type": query_type,
                                "professor": teacher_key,
                                "time": time_query,
                                "day": day_query
                            }
        
        # If no pattern matches, try to find if it's just a teacher name
        teacher_key = self.find_teacher_by_name(user_input)
        if teacher_key:
            print(f"✅ Found teacher by name: '{teacher_key}'")
            return {
                "type": "teacher_info",
                "professor": teacher_key,
                "time": None,
                "day": None
            }
        
        print(f"❌ No patterns matched for: '{user_input}'")
        return {"type": "unknown", "professor": None, "time": None, "day": None}

    # =========================================================================
    # RESPONSE GENERATION METHODS
    # =========================================================================
    def get_professor_office(self, professor_name):
        """Get the exact office/faculty room location for a professor"""
        professor_key = self.find_teacher_by_name(professor_name)
        
        if not professor_key:
            return f"❌ No information found for {professor_name}."
        
        professor_info = self.teachers_info[professor_key]
        office_location = professor_info['office']
        
        if office_location and office_location != "TBA":
            return f"🏢 {professor_info['name']}'s office/faculty room is at: {office_location}"
        else:
            return f"❌ Office location for {professor_info['name']} is not yet assigned (TBA)."

    def check_professor_availability(self, professor_name, time_query, day_query=None):
        """Check if a professor is free at a specific time using direct schedule parsing"""
        professor_key = self.find_teacher_by_name(professor_name)
        
        if not professor_key:
            return f"❌ No schedule found for {professor_name}."
        
        if professor_key not in self.teacher_schedules:
            return f"❌ No schedule available for {self.teachers_info[professor_key]['name']}."
        
        schedule_text = self.teacher_schedules[professor_key]["schedule"]
        professor_display_name = self.teachers_info[professor_key]["name"]
        
        # Use direct parsing first
        if day_query:
            activity, match_type = self.get_schedule_for_day_time(schedule_text, day_query, time_query)
            
            if activity is not None:
                is_available = self.is_available_activity(activity)
                
                if is_available:
                    return f"✅ YES. {professor_display_name} is available for consultation at {time_query} on {day_query.capitalize()}.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"
                else:
                    return f"❌ NO. {professor_display_name} is teaching {activity} at {time_query} on {day_query.capitalize()} and is NOT available for consultation.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"
            else:
                return f"❓ Could not find specific schedule information for {time_query} on {day_query.capitalize()}. Please check the schedule for available times.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"
        
        return f"❓ Please specify a day to check availability.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"

    def check_professor_location_at_time(self, professor_name, time_query, day_query=None):
        """Check where a professor is at a specific time"""
        professor_key = self.find_teacher_by_name(professor_name)
        
        if not professor_key:
            return f"❌ No information found for {professor_name}."
        
        if professor_key not in self.teacher_schedules:
            return f"❌ No schedule available for {self.teachers_info[professor_key]['name']}."
        
        schedule_text = self.teacher_schedules[professor_key]["schedule"]
        professor_display_name = self.teachers_info[professor_key]["name"]
        
        # Use direct parsing first
        if day_query:
            activity, match_type = self.get_schedule_for_day_time(schedule_text, day_query, time_query)
            
            if activity is not None:
                # Clean the activity string - remove any leftover time indicators
                clean_activity = re.sub(r'^\s*(?:AM|PM)\s*', '', activity, flags=re.IGNORECASE)
                clean_activity = clean_activity.strip()
                
                # Extract just the room/location part if it's a teaching activity
                if any(indicator in clean_activity.lower() for indicator in ['cpe', 'ee', 'math', 'engg', 'room', 'lab', 'aeb', 'coe']):
                    # This is a teaching activity, extract the location
                    location_match = re.search(r'\((.*?)\)', clean_activity)
                    if location_match:
                        location = location_match.group(1)
                    else:
                        # Try to find room numbers or location indicators
                        room_match = re.search(r'(?:room|rm|lab|cl)\s*(\d+)', clean_activity, re.IGNORECASE)
                        if room_match:
                            location = f"Room {room_match.group(1)}"
                        else:
                            location = clean_activity
                else:
                    location = clean_activity
                
                return f"📍 {professor_display_name} is at {location} at {time_query} on {day_query.capitalize()}.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"
            else:
                return f"❓ Could not find specific location for {time_query} on {day_query.capitalize()}. Please check the schedule.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"
        
        return f"❓ Please specify a day to check location.\n\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"

    def get_teacher_schedule(self, teacher_name):
        """Get schedule for a specific teacher - ALWAYS displays full schedule"""
        print(f"📋 Getting schedule for: '{teacher_name}'")
        
        teacher_key = self.find_teacher_by_name(teacher_name)
        
        if not teacher_key:
            available_teachers = "\n".join([f"• {info['name']}" for info in self.teachers_info.values()])
            return f"❌ No information found for '{teacher_name}'.\n\nAvailable teachers:\n{available_teachers}"
        
        print(f"📋 Teacher key found: {teacher_key}")
        
        if teacher_key not in self.teacher_schedules:
            available_schedules = "\n".join([f"• {self.teachers_info[k]['name']}" for k in self.teacher_schedules.keys()])
            return f"❌ No schedule available for {self.teachers_info[teacher_key]['name']}.\n\nProfessors with available schedules:\n{available_schedules}"
        
        schedule_data = self.teacher_schedules[teacher_key]
        teacher_info = self.teachers_info[teacher_key]
        
        print(f"📋 Schedule data found for {teacher_info['name']}")
        
        # Create a clean, formatted response - ALWAYS show full schedule
        response = f"📅 **FULL SCHEDULE FOR {teacher_info['name'].upper()}**\n\n"
        response += f"📚 **Subject:** {teacher_info['subject']}\n"
        response += f"🏢 **Office:** {teacher_info['office']}\n\n"
        response += "**COMPLETE WEEKLY SCHEDULE (Monday to Sunday):**\n"
        response += "═" * 50 + "\n"
        response += schedule_data['schedule']
        response += "\n" + "═" * 50
        response += "\n\n💡 *Schedule displayed exactly as recorded in the system*"
        
        return response

    def get_teacher_info(self, teacher_name):
        """Get basic information about a teacher"""
        teacher_key = self.find_teacher_by_name(teacher_name)
        
        if not teacher_key:
            return f"❌ No information found for {teacher_name}."
        
        info = self.teachers_info[teacher_key]
        response = f"**{info['name']}**\n\n"
        response += f"📚 **Subject:** {info['subject']}\n"
        response += f"🏢 **Office:** {info['office']}\n\n"
        
        if teacher_key in self.teacher_schedules:
            response += "✅ Schedule information is available!\n"
            response += "💡 You can ask about their schedule, availability, or current location!\n"
        else:
            response += "❌ Schedule information is not available.\n"
            response += "📋 Available professors with schedules:\n"
            for key in self.teacher_schedules.keys():
                response += f"• {self.teachers_info[key]['name']}\n"
        
        response += "\n💡 You can use Ma'am, Sir, or Prof. when asking about faculty members!"
        
        return response

    # =========================================================================
    # OLLAMA INTEGRATION AND UTILITY METHODS
    # =========================================================================
    def query_ollama(self, prompt):
        """Query local Ollama server with Llama2 model"""
        try:
            url = "http://localhost:11434/api/generate"
            
            payload = {
                "model": "llama2",
                "prompt": prompt,
                "stream": False
            }
            
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            
            data = response.json()
            return data.get("response", "Sorry, I couldn't generate a response.")
            
        except requests.exceptions.ConnectionError:
            return """⚠️ **Cannot connect to Ollama** 

Please make sure Ollama is running on your local machine.

**To set up Ollama:**
1. Visit https://ollama.ai/ and download for your OS
2. Install and run Ollama
3. Open terminal and run: `ollama pull llama2`
4. Ensure the service is running on port 11434

Once installed, refresh this page and try again!"""
        
        except requests.exceptions.Timeout:
            return "⚠️ Request timeout. Ollama is taking too long to respond."
        
        except Exception as e:
            return f"⚠️ Error connecting to Ollama: {str(e)}"

    def clean_response(self, response):
        """Clean and complete the response"""
        if not response:
            return "I couldn't find that information in the schedule."
        
        response = response.strip()
        
        # If response ends mid-sentence, try to complete it
        if response and not response.endswith(('.', '!', '?')):
            # Find the last complete sentence
            sentences = re.split(r'[.!?]', response)
            if sentences and sentences[-1].strip():
                # If the last part is substantial, keep it
                last_part = sentences[-1].strip()
                if len(last_part.split()) > 3:  # If it has more than 3 words
                    response = response
                else:
                    # Otherwise, take all but the last incomplete part
                    response = '.'.join(sentences[:-1]) + '.' if len(sentences) > 1 else response
            else:
                response = '.'.join(sentences[:-1]) + '.' if len(sentences) > 1 else response
        
        return response

    def clear_history(self):
        """Clear conversation history"""
        self.conversation_history = []

    # =========================================================================
    # MAIN RESPONSE METHOD
    # =========================================================================
    def get_response(self, user_message, user_context=""):
        """
        Get response from Ollama model with engineering context and teachers database
        """
        try:
            print(f"\n=== NEW QUERY: '{user_message}' ===")
            
            # First check for schedule-related queries with common typos
            user_message_lower = user_message.lower()
            
            # Handle common schedule typos and apostrophe variations
            schedule_typos = {
                'seedule': 'schedule',
                'scedule': 'schedule', 
                'shedule': 'schedule',
                'schedul': 'schedule',
                'scedul': 'schedule',
                'timetable': 'schedule',
                'time table': 'schedule',
                '’': "'",  # Handle different apostrophe types
                '‘': "'",  # Handle different apostrophe types
                'ma’am': "ma'am",
                'maaam': "ma'am",
                'ma am': "ma'am",
                'prof.': 'prof ',
                'professor': 'prof '
            }
            
            # Replace common typos in the message
            corrected_message = user_message_lower
            for typo, correct in schedule_typos.items():
                corrected_message = corrected_message.replace(typo, correct)
            
            print(f"🔄 Original: '{user_message}' -> Corrected: '{corrected_message}'")
            
            # Use corrected message for classification
            query_data = self.classify_query(corrected_message)
            
            print(f"🎯 Query type: {query_data['type']}, Professor: {query_data['professor']}")
            
            # Handle based on query type
            if query_data["type"] == "location_at_time" and query_data["professor"] and query_data["time"]:
                response = self.check_professor_location_at_time(
                    query_data["professor"], 
                    query_data["time"], 
                    query_data["day"]
                )
                print(f"📍 Location response: {response[:100]}...")
                return response
            
            elif query_data["type"] == "office_location" and query_data["professor"]:
                response = self.get_professor_office(query_data["professor"])
                print(f"🏢 Office response: {response[:100]}...")
                return response
            
            elif query_data["type"] == "availability" and query_data["professor"] and query_data["time"]:
                response = self.check_professor_availability(
                    query_data["professor"], 
                    query_data["time"], 
                    query_data["day"]
                )
                print(f"⏰ Availability response: {response[:100]}...")
                return response
            
            elif query_data["type"] == "schedule" and query_data["professor"]:
                response = self.get_teacher_schedule(query_data["professor"])
                print(f"📅 Schedule response: {response[:100]}...")
                return response
            
            elif query_data["type"] == "teacher_info" and query_data["professor"]:
                response = self.get_teacher_info(query_data["professor"])
                print(f"👤 Teacher info response: {response[:100]}...")
                return response
            
            # Check cache for general questions
            if user_message in self.api_cache:
                print("💾 Using cached response")
                return self.api_cache[user_message]
            
            # Fallback to general AI response
            print("🤖 Using Ollama fallback")
            system_prompt = f"""You are KITE-AI, a friendly AI assistant for Computer Engineering students. 
    Answer questions directly and concisely.

    User Context: {user_context}

    Question: {user_message}

    Provide a clear, direct answer in one complete sentence:"""
            
            bot_response = self.query_ollama(f"{system_prompt}")
            bot_response = self.clean_response(bot_response)
            
            # Update conversation history
            self.conversation_history.append({"role": "user", "content": user_message})
            self.conversation_history.append({"role": "assistant", "content": bot_response})
            
            # Limit history size
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]
            
            # Save to cache
            self.api_cache[user_message] = bot_response
            self.save_cache()
            
            return bot_response
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return f"Error processing your request: {str(e)}"


# =============================================================================
# GLOBAL CHATBOT INSTANCE
# =============================================================================
chatbot = CPEChatbot()