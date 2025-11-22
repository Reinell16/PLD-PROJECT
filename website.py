from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_bcrypt import Bcrypt
import heapq
import os
import json
from datetime import datetime
import re
import ollama

app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-this-in-production'  # Change this in production!
bcrypt = Bcrypt(app)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
def is_valid_email(email):
    """Validate email format using regex - catches most common errors"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


# =============================================================================
# CHATBOT INITIALIZATION
# =============================================================================
try:
    # Try to import the chatbot class
    from cpe_chatbot import CPEChatbot
    chatbot = CPEChatbot()
    OLLAMA_AVAILABLE = True
    print("✅ CPEChatbot loaded successfully")
    print(f"✅ Loaded {len(chatbot.teachers_info)} teachers and {len(chatbot.teacher_schedules)} schedules")
except ImportError as e:
    OLLAMA_AVAILABLE = False
    chatbot = None
    print(f"❌ CPEChatbot import failed: {e}")
except Exception as e:
    OLLAMA_AVAILABLE = False
    chatbot = None
    print(f"❌ CPEChatbot initialization failed: {e}")


# =============================================================================
# USER MANAGEMENT CLASS
# =============================================================================
class UserManager:
    def __init__(self, filename="users.json"):
        self.filename = filename
        self.users = self.load_users()

    def load_users(self):
        if os.path.exists(self.filename):
            try:
                with open(self.filename, "r") as file:
                    return json.load(file)
            except (json.JSONDecodeError, Exception):
                return {}
        return {}

    def save_users(self):
        with open(self.filename, "w") as file:
            json.dump(self.users, file, indent=2)

    def register_user(self, username, email, password):
        # Check if username already exists
        if username in self.users:
            return False, "Username already exists"
        
        # Check if email already exists
        for user_data in self.users.values():
            if user_data.get('email') == email:
                return False, "Email already registered"
        
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        user_id = str(len(self.users) + 1)
        
        self.users[username] = {
            'user_id': user_id,
            'email': email,
            'password': hashed_password,
            'created_at': datetime.now().isoformat()
        }
        
        # Create user-specific task file
        user_task_file = f"tasks_{user_id}.txt"
        if not os.path.exists(user_task_file):
            open(user_task_file, 'w').close()
        
        self.save_users()
        return True, "User registered successfully"

    def verify_user(self, username, password):
        user = self.users.get(username)
        if user and bcrypt.check_password_hash(user['password'], password):
            return True, user
        return False, "Invalid username or password"


# =============================================================================
# TASK MANAGER CLASS
# =============================================================================
class TaskManager:
    def __init__(self, user_id=None):
        self.user_id = user_id
        self.filename = f"tasks_{user_id}.txt" if user_id else "tasks.txt"
        self.tasks = []
        self.load_tasks()

    def get_priority_label(self, priority):
        labels = {
            0: "ASAP",
            1: "Tomorrow", 
            2: "This Week",
            3: "Soon",
            4: "Ongoing",
            5: "Done"
        }
        return labels.get(priority, "Soon")

    def load_tasks(self):
        if os.path.exists(self.filename):
            with open(self.filename, "r") as file:
                for line in file:
                    line = line.strip()
                    if "|" in line:
                        try:
                            parts = line.split("|")
                            if len(parts) >= 4:
                                description = parts[0]
                                due_date = parts[1]
                                priority = int(parts[2])
                                created_at = parts[3] if len(parts) > 3 else ""
                                heapq.heappush(self.tasks, (priority, description, due_date, created_at))
                        except ValueError:
                            continue

    def save_tasks(self):
        with open(self.filename, "w") as file:
            for priority, description, due_date, created_at in self.tasks:
                file.write(f"{description}|{due_date}|{priority}|{created_at}\n")

    def add_task(self, description, due_date, priority):
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        heapq.heappush(self.tasks, (priority, description, due_date, created_at))
        self.save_tasks()
        priority_label = self.get_priority_label(priority)
        return {"success": True, "message": f"Task added: {description}", "priority": priority_label}

    def remove_task(self, index):
        if not self.tasks or index < 0 or index >= len(self.tasks):
            return {"success": False, "message": "Invalid task index"}
        
        sorted_tasks = sorted(self.tasks)
        task_to_remove = sorted_tasks[index]
        self.tasks.remove(task_to_remove)
        heapq.heapify(self.tasks)
        self.save_tasks()
        return {"success": True, "message": f"Removed: {task_to_remove[1]}"}

    def get_tasks(self):
        sorted_tasks = sorted(self.tasks)
        tasks_list = []
        for idx, (priority, description, due_date, created_at) in enumerate(sorted_tasks):
            tasks_list.append({
                "index": idx,
                "priority": priority,
                "priority_label": self.get_priority_label(priority),
                "description": description,
                "due_date": due_date,
                "created_at": created_at
            })
        return tasks_list

    def update_task_priority(self, index, new_priority):
        if not self.tasks or index < 0 or index >= len(self.tasks):
            return {"success": False, "message": "Invalid task index"}
        
        sorted_tasks = sorted(self.tasks)
        old_task = sorted_tasks[index]
        
        self.tasks.remove(old_task)
        new_task = (new_priority, old_task[1], old_task[2], old_task[3])
        heapq.heappush(self.tasks, new_task)
        self.save_tasks()
        
        return {"success": True, "message": f"Task priority updated to {self.get_priority_label(new_priority)}"}


# =============================================================================
# MANAGER INITIALIZATION
# =============================================================================
user_manager = UserManager()


# =============================================================================
# AUTHENTICATION HELPERS
# =============================================================================
def get_task_manager():
    user_id = session.get('user_id')
    return TaskManager(user_id)

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


# =============================================================================
# AUTHENTICATION ROUTES
# =============================================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logged_in'):
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            return render_template('login.html', error="Please fill in all fields")
        
        success, result = user_manager.verify_user(username, password)
        if success:
            session['user_id'] = result['user_id']
            session['username'] = username
            session['logged_in'] = True
            return redirect(url_for('home'))
        else:
            return render_template('login.html', error=result)
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if session.get('logged_in'):
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if not all([username, email, password, confirm_password]):
            return render_template('signup.html', error="Please fill in all fields")
        
        # Email validation
        if not is_valid_email(email):
            return render_template('signup.html', error="Please enter a valid email address (example: user@domain.com)")
        
        if password != confirm_password:
            return render_template('signup.html', error="Passwords do not match")
        
        if len(password) < 6:
            return render_template('signup.html', error="Password must be at least 6 characters")
        
        success, message = user_manager.register_user(username, email, password)
        if success:
            return redirect(url_for('login', success="Account created successfully! Please login."))
        else:
            return render_template('signup.html', error=message)
    
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


# =============================================================================
# PAGE ROUTES
# =============================================================================
@app.route('/')
def home():
    return render_template('index.html', 
                         logged_in=session.get('logged_in'), 
                         username=session.get('username'))

@app.route('/engineering-kits')
@login_required
def engineering_kits():
    return render_template('engineering_kits.html', 
                         logged_in=session.get('logged_in'), 
                         username=session.get('username'))

@app.route('/task-manager')
@login_required
def task_manager_route():
    return render_template('task_manager.html', 
                         logged_in=session.get('logged_in'), 
                         username=session.get('username'))

@app.route('/ai-chatbot')
@login_required
def ai_chatbot():
    return render_template('ai_chatbot.html', 
                         logged_in=session.get('logged_in'), 
                         username=session.get('username'))

@app.route('/educational-materials')
@login_required
def educational_materials():
    return render_template('educational_materials.html', 
                         logged_in=session.get('logged_in'), 
                         username=session.get('username'))


# =============================================================================
# CHATBOT API ROUTES
# =============================================================================
@app.route('/ai-chatbot/send-message', methods=['POST'])
@login_required
def send_chat_message():
    if not OLLAMA_AVAILABLE or chatbot is None:
        return jsonify({"error": "Chatbot service is currently unavailable. Please make sure Ollama is installed and running."}), 503
    
    data = request.json
    user_message = data.get('message', '').strip()
    user_context = data.get('context', '')
    
    if not user_message:
        return jsonify({"error": "Message cannot be empty"}), 400
    
    try:
        response = chatbot.get_response(user_message, user_context)
        return jsonify({
            "response": response,
            "timestamp": datetime.now().strftime("%H:%M:%S")
        })
    except Exception as e:
        print(f"Chatbot error: {e}")
        return jsonify({"error": f"Failed to get response: {str(e)}"}), 500

@app.route('/ai-chatbot/clear-history', methods=['POST'])
@login_required
def clear_chat_history():
    if not OLLAMA_AVAILABLE or chatbot is None:
        return jsonify({"error": "Chatbot service is currently unavailable"}), 503
    
    try:
        chatbot.clear_history()
        return jsonify({"success": True, "message": "Chat history cleared"})
    except Exception as e:
        return jsonify({"error": f"Failed to clear history: {str(e)}"}), 500

@app.route('/ai-chatbot/teachers', methods=['GET'])
@login_required
def get_all_teachers():
    """Get all teachers information"""
    try:
        if chatbot:
            teachers = chatbot.teachers_info
            return jsonify({"teachers": teachers})
        else:
            return jsonify({"error": "Chatbot not available"}), 503
    except Exception as e:
        return jsonify({"error": f"Failed to get teachers: {str(e)}"}), 500

@app.route('/ai-chatbot/teachers/search', methods=['POST'])
@login_required
def search_teachers():
    """Search for teachers by name or subject"""
    if not chatbot:
        return jsonify({"error": "Chatbot not available"}), 503
        
    data = request.json
    query = data.get('query', '').strip().lower()
    
    if not query:
        return jsonify({"error": "Search query cannot be empty"}), 400
    
    try:
        # Simple search implementation
        results = {}
        for key, teacher_info in chatbot.teachers_info.items():
            if (query in key or 
                query in teacher_info['name'].lower() or 
                query in teacher_info['subject'].lower()):
                results[key] = teacher_info
        
        return jsonify({"results": results})
    except Exception as e:
        return jsonify({"error": f"Failed to search teachers: {str(e)}"}), 500


# =============================================================================
# TASK MANAGER API ROUTES
# =============================================================================
@app.route('/task-manager/tasks', methods=['GET'])
@login_required
def get_tasks():
    task_manager = get_task_manager()
    tasks = task_manager.get_tasks()
    return jsonify({"tasks": tasks})

@app.route('/task-manager/add', methods=['POST'])
@login_required
def add_task():
    task_manager = get_task_manager()
    data = request.json
    description = data.get('description', '').strip()
    due_date = data.get('due_date', '')
    priority = int(data.get('priority', 3))
    
    if not description:
        return jsonify({"success": False, "message": "Task description cannot be empty"})
    
    result = task_manager.add_task(description, due_date, priority)
    return jsonify(result)

@app.route('/task-manager/remove', methods=['POST'])
@login_required
def remove_task():
    task_manager = get_task_manager()
    data = request.json
    index = data.get('index', -1)
    result = task_manager.remove_task(index)
    return jsonify(result)

@app.route('/task-manager/update-priority', methods=['POST'])
@login_required
def update_task_priority():
    task_manager = get_task_manager()
    data = request.json
    index = data.get('index', -1)
    new_priority = int(data.get('new_priority', 3))
    result = task_manager.update_task_priority(index, new_priority)
    return jsonify(result)


# =============================================================================
# ENGINEERING KITS API ROUTES
# =============================================================================
@app.route('/calculate/physics', methods=['POST'])
@login_required
def calculate_physics():
    data = request.json
    formula = data.get('formula')
    
    try:
        if formula == "force":
            m = float(data.get('mass', 0))
            a = float(data.get('acceleration', 0))
            result = m * a
            return jsonify({"result": f"{result:.2f} N", "calculation": f"F = {m} × {a} = {result:.2f} N"})
        
        elif formula == "work":
            F = float(data.get('force', 0))
            d = float(data.get('distance', 0))
            result = F * d
            return jsonify({"result": f"{result:.2f} J", "calculation": f"W = {F} × {d} = {result:.2f} J"})
        
        elif formula == "power":
            W = float(data.get('work', 0))
            t = float(data.get('time', 0))
            if t == 0:
                return jsonify({"error": "Time cannot be zero"})
            result = W / t
            return jsonify({"result": f"{result:.2f} W", "calculation": f"P = {W} ÷ {t} = {result:.2f} W"})
        
        elif formula == "kinetic_energy":
            m = float(data.get('mass', 0))
            v = float(data.get('velocity', 0))
            result = 0.5 * m * v ** 2
            return jsonify({"result": f"{result:.2f} J", "calculation": f"KE = 0.5 × {m} × {v}² = {result:.2f} J"})
        
        elif formula == "potential_energy":
            m = float(data.get('mass', 0))
            g = float(data.get('gravity', 9.81))
            h = float(data.get('height', 0))
            result = m * g * h
            return jsonify({"result": f"{result:.2f} J", "calculation": f"PE = {m} × {g} × {h} = {result:.2f} J"})
    
    except ValueError:
        return jsonify({"error": "Invalid input values"})
    
    return jsonify({"error": "Unknown formula"})

@app.route('/convert/unit', methods=['POST'])
@login_required
def convert_unit():
    data = request.json
    conv_type = data.get('type')
    value = float(data.get('value', 0))
    
    try:
        if conv_type == "length_m_to_ft":
            result = value * 3.28084
            return jsonify({"result": f"{result:.2f} ft", "conversion": f"{value} m = {result:.2f} ft"})
        
        elif conv_type == "length_ft_to_m":
            result = value / 3.28084
            return jsonify({"result": f"{result:.2f} m", "conversion": f"{value} ft = {result:.2f} m"})
        
        elif conv_type == "mass_kg_to_lb":
            result = value * 2.20462
            return jsonify({"result": f"{result:.2f} lb", "conversion": f"{value} kg = {result:.2f} lb"})
        
        elif conv_type == "mass_lb_to_kg":
            result = value / 2.20462
            return jsonify({"result": f"{result:.2f} kg", "conversion": f"{value} lb = {result:.2f} kg"})
        
        elif conv_type == "temp_c_to_f":
            result = (value * 9/5) + 32
            return jsonify({"result": f"{result:.2f}°F", "conversion": f"{value}°C = {result:.2f}°F"})
        
        elif conv_type == "temp_f_to_c":
            result = (value - 32) * 5/9
            return jsonify({"result": f"{result:.2f}°C", "conversion": f"{value}°F = {result:.2f}°C"})
        
        elif conv_type == "speed_kmh_to_mph":
            result = value * 0.621371
            return jsonify({"result": f"{result:.2f} mph", "conversion": f"{value} km/h = {result:.2f} mph"})
        
        elif conv_type == "speed_mph_to_kmh":
            result = value / 0.621371
            return jsonify({"result": f"{result:.2f} km/h", "conversion": f"{value} mph = {result:.2f} km/h"})
    
    except ValueError:
        return jsonify({"error": "Invalid input value"})
    
    return jsonify({"error": "Unknown conversion type"})

@app.route('/calculate/electrical', methods=['POST'])
@login_required
def calculate_electrical():
    data = request.json
    calculation = data.get('calculation')
    
    try:
        if calculation == "ohms_law":
            I = float(data.get('current', 0))
            R = float(data.get('resistance', 0))
            result = I * R
            return jsonify({"result": f"{result:.2f} V", "calculation": f"V = {I} × {R} = {result:.2f} V"})
        
        elif calculation == "power":
            V = float(data.get('voltage', 0))
            I = float(data.get('current', 0))
            result = V * I
            return jsonify({"result": f"{result:.2f} W", "calculation": f"P = {V} × {I} = {result:.2f} W"})
        
        elif calculation == "series_resistance":
            resistors = data.get('resistors', '')
            values = [float(r.strip()) for r in resistors.split(',') if r.strip()]
            result = sum(values)
            return jsonify({"result": f"{result:.2f} Ω", "calculation": f"R_total = {' + '.join(map(str, values))} = {result:.2f} Ω"})
        
        elif calculation == "parallel_resistance":
            resistors = data.get('resistors', '')
            values = [float(r.strip()) for r in resistors.split(',') if r.strip() if float(r.strip()) != 0]
            if not values:
                return jsonify({"error": "No valid resistors provided"})
            total = 1 / sum(1/r for r in values)
            return jsonify({"result": f"{total:.2f} Ω", "calculation": f"1/R_total = 1/({' + 1/'.join(map(str, values))}) = {total:.2f} Ω"})
    
    except ValueError:
        return jsonify({"error": "Invalid input values"})
    except ZeroDivisionError:
        return jsonify({"error": "Cannot divide by zero"})
    
    return jsonify({"error": "Unknown calculation"})


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================
if __name__ == '__main__':
    app.run(debug=True)