// Physics Calculator Input Templates
const physicsInputs = {
    force: `
        <div class="input-group">
            <label for="mass">Mass (kg):</label>
            <input type="number" id="mass" step="any" placeholder="Enter mass in kilograms">
        </div>
        <div class="input-group">
            <label for="acceleration">Acceleration (m/s²):</label>
            <input type="number" id="acceleration" step="any" placeholder="Enter acceleration">
        </div>
    `,
    work: `
        <div class="input-group">
            <label for="force">Force (N):</label>
            <input type="number" id="force" step="any" placeholder="Enter force in newtons">
        </div>
        <div class="input-group">
            <label for="distance">Distance (m):</label>
            <input type="number" id="distance" step="any" placeholder="Enter distance in meters">
        </div>
    `,
    power: `
        <div class="input-group">
            <label for="work">Work (J):</label>
            <input type="number" id="work" step="any" placeholder="Enter work in joules">
        </div>
        <div class="input-group">
            <label for="time">Time (s):</label>
            <input type="number" id="time" step="any" placeholder="Enter time in seconds">
        </div>
    `,
    kinetic_energy: `
        <div class="input-group">
            <label for="mass">Mass (kg):</label>
            <input type="number" id="mass" step="any" placeholder="Enter mass in kilograms">
        </div>
        <div class="input-group">
            <label for="velocity">Velocity (m/s):</label>
            <input type="number" id="velocity" step="any" placeholder="Enter velocity">
        </div>
    `,
    potential_energy: `
        <div class="input-group">
            <label for="mass">Mass (kg):</label>
            <input type="number" id="mass" step="any" placeholder="Enter mass in kilograms">
        </div>
        <div class="input-group">
            <label for="gravity">Gravity (m/s²):</label>
            <input type="number" id="gravity" value="9.81" step="any">
        </div>
        <div class="input-group">
            <label for="height">Height (m):</label>
            <input type="number" id="height" step="any" placeholder="Enter height in meters">
        </div>
    `
};

// Electrical Input Templates
const electricalInputs = {
    ohms_law: `
        <div class="input-group">
            <label for="current">Current (A):</label>
            <input type="number" id="current" step="any" placeholder="Enter current in amperes">
        </div>
        <div class="input-group">
            <label for="resistance">Resistance (Ω):</label>
            <input type="number" id="resistance" step="any" placeholder="Enter resistance in ohms">
        </div>
    `,
    power: `
        <div class="input-group">
            <label for="voltage">Voltage (V):</label>
            <input type="number" id="voltage" step="any" placeholder="Enter voltage in volts">
        </div>
        <div class="input-group">
            <label for="current">Current (A):</label>
            <input type="number" id="current" step="any" placeholder="Enter current in amperes">
        </div>
    `,
    series_resistance: `
        <div class="input-group">
            <label for="resistors">Resistances (comma-separated, Ω):</label>
            <input type="text" id="resistors" placeholder="e.g., 10, 20, 30">
        </div>
    `,
    parallel_resistance: `
        <div class="input-group">
            <label for="resistors">Resistances (comma-separated, Ω):</label>
            <input type="text" id="resistors" placeholder="e.g., 10, 20, 30">
        </div>
    `
};

// Initialize dynamic inputs
document.addEventListener('DOMContentLoaded', function() {
    // Physics formula change
    const physicsFormula = document.getElementById('physics-formula');
    const electricalCalculation = document.getElementById('electrical-calculation');
    
    if (physicsFormula) {
        physicsFormula.addEventListener('change', function() {
            const formula = this.value;
            document.getElementById('physics-inputs').innerHTML = physicsInputs[formula] || '';
        });
    }

    if (electricalCalculation) {
        electricalCalculation.addEventListener('change', function() {
            const calculation = this.value;
            document.getElementById('electrical-inputs').innerHTML = electricalInputs[calculation] || '';
        });
    }

    // Initialize with default inputs
    if (document.getElementById('physics-inputs')) {
        document.getElementById('physics-inputs').innerHTML = physicsInputs.force;
    }
    if (document.getElementById('electrical-inputs')) {
        document.getElementById('electrical-inputs').innerHTML = electricalInputs.ohms_law;
    }
});

// Physics Calculation
async function calculatePhysics(event) {
    const formula = document.getElementById('physics-formula').value;
    const resultDiv = document.getElementById('physics-result');
    const calculateBtn = event.target;
    
    // Show loading state
    const originalText = calculateBtn.textContent;
    calculateBtn.textContent = 'Calculating...';
    calculateBtn.disabled = true;
    
    let data = { formula: formula };
    
    // Collect inputs based on formula - use simple IDs
    try {
        const physicsContainer = document.getElementById('physics-inputs');
        
        if (formula === 'force') {
            data.mass = parseFloat(physicsContainer.querySelector('#mass').value);
            data.acceleration = parseFloat(physicsContainer.querySelector('#acceleration').value);
        } else if (formula === 'work') {
            data.force = parseFloat(physicsContainer.querySelector('#force').value);
            data.distance = parseFloat(physicsContainer.querySelector('#distance').value);
        } else if (formula === 'power') {
            data.work = parseFloat(physicsContainer.querySelector('#work').value);
            data.time = parseFloat(physicsContainer.querySelector('#time').value);
        } else if (formula === 'kinetic_energy') {
            data.mass = parseFloat(physicsContainer.querySelector('#mass').value);
            data.velocity = parseFloat(physicsContainer.querySelector('#velocity').value);
        } else if (formula === 'potential_energy') {
            data.mass = parseFloat(physicsContainer.querySelector('#mass').value);
            data.gravity = parseFloat(physicsContainer.querySelector('#gravity').value);
            data.height = parseFloat(physicsContainer.querySelector('#height').value);
        }

        // Validate inputs
        for (let key in data) {
            if (key !== 'formula' && (isNaN(data[key]) || data[key] === '')) {
                throw new Error('Please fill in all fields with valid numbers');
            }
        }

        const response = await fetch('/calculate/physics', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();
        
        if (result.error) {
            resultDiv.className = 'result-box error';
            resultDiv.innerHTML = `❌ ${result.error}`;
        } else {
            resultDiv.className = 'result-box success';
            resultDiv.innerHTML = `
                <strong>🎯 Result:</strong> ${result.result}<br>
                <small>📝 ${result.calculation}</small>
            `;
        }
    } catch (error) {
        resultDiv.className = 'result-box error';
        resultDiv.innerHTML = `❌ ${error.message || 'Network error. Please try again.'}`;
    } finally {
        // Restore button state
        calculateBtn.textContent = originalText;
        calculateBtn.disabled = false;
    }
}

// Unit Conversion
async function convertUnit(event) {
    const convType = document.getElementById('conversion-type').value;
    const value = document.getElementById('conversion-value').value;
    const resultDiv = document.getElementById('conversion-result');
    const convertBtn = event.target;

    if (!value || isNaN(parseFloat(value))) {
        resultDiv.className = 'result-box error';
        resultDiv.innerHTML = '❌ Please enter a valid number to convert';
        return;
    }

    // Show loading state
    const originalText = convertBtn.textContent;
    convertBtn.textContent = 'Converting...';
    convertBtn.disabled = true;

    try {
        const response = await fetch('/convert/unit', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                type: convType,
                value: parseFloat(value)
            })
        });

        const result = await response.json();
        
        if (result.error) {
            resultDiv.className = 'result-box error';
            resultDiv.innerHTML = `❌ ${result.error}`;
        } else {
            resultDiv.className = 'result-box success';
            resultDiv.innerHTML = `
                <strong>🔄 Converted:</strong> ${result.result}<br>
                <small>📐 ${result.conversion}</small>
            `;
        }
    } catch (error) {
        resultDiv.className = 'result-box error';
        resultDiv.innerHTML = '❌ Network error. Please try again.';
    } finally {
        // Restore button state
        convertBtn.textContent = originalText;
        convertBtn.disabled = false;
    }
}

// Electrical Calculation
async function calculateElectrical(event) {
    const calculation = document.getElementById('electrical-calculation').value;
    const resultDiv = document.getElementById('electrical-result');
    const calculateBtn = event.target;
    
    // Show loading state
    const originalText = calculateBtn.textContent;
    calculateBtn.textContent = 'Calculating...';
    calculateBtn.disabled = true;
    
    let data = { calculation: calculation };
    
    // Collect inputs based on calculation
    try {
        const electricalContainer = document.getElementById('electrical-inputs');
        
        if (calculation === 'ohms_law') {
            data.current = parseFloat(electricalContainer.querySelector('#current').value);
            data.resistance = parseFloat(electricalContainer.querySelector('#resistance').value);
        } else if (calculation === 'power') {
            data.voltage = parseFloat(electricalContainer.querySelector('#voltage').value);
            data.current = parseFloat(electricalContainer.querySelector('#current').value);
        } else if (calculation === 'series_resistance' || calculation === 'parallel_resistance') {
            data.resistors = electricalContainer.querySelector('#resistors').value;
            
            // Validate resistors input
            if (!data.resistors.trim()) {
                throw new Error('Please enter resistor values');
            }
        }

        // Validate numeric inputs
        if (calculation !== 'series_resistance' && calculation !== 'parallel_resistance') {
            for (let key in data) {
                if (key !== 'calculation' && key !== 'resistors' && (isNaN(data[key]) || data[key] === '')) {
                    throw new Error('Please fill in all fields with valid numbers');
                }
            }
        }

        const response = await fetch('/calculate/electrical', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();
        
        if (result.error) {
            resultDiv.className = 'result-box error';
            resultDiv.innerHTML = `❌ ${result.error}`;
        } else {
            resultDiv.className = 'result-box success';
            resultDiv.innerHTML = `
                <strong>⚡ Result:</strong> ${result.result}<br>
                <small>🔧 ${result.calculation}</small>
            `;
        }
    } catch (error) {
        resultDiv.className = 'result-box error';
        resultDiv.innerHTML = `❌ ${error.message || 'Network error. Please try again.'}`;
    } finally {
        // Restore button state
        calculateBtn.textContent = originalText;
        calculateBtn.disabled = false;
    }
}

// Add keyboard support
document.addEventListener('keypress', function(event) {
    if (event.key === 'Enter') {
        // Find which card is active and trigger calculation
        const activeElement = document.activeElement;
        if (activeElement.closest('.kit-card')) {
            const card = activeElement.closest('.kit-card');
            const buttons = card.querySelectorAll('.calculate-btn');
            if (buttons.length > 0) {
                // Create a synthetic event object
                const syntheticEvent = { target: buttons[0] };
                
                const cardIndex = Array.from(document.querySelectorAll('.kit-card')).indexOf(card);
                if (cardIndex === 0) calculatePhysics(syntheticEvent);
                else if (cardIndex === 1) convertUnit(syntheticEvent);
                else if (cardIndex === 2) calculateElectrical(syntheticEvent);
            }
        }
    }
});