import secrets
import subprocess
import sys
from flask import Flask, render_template, request, flash, redirect, url_for, session, jsonify
import ipaddress
from urllib.parse import urlparse
from pathlib import Path
from datetime import datetime
import os

# RedKit imports
from redkit.plugin_manager import PluginManager
from redkit.config import load_config, save_config, LOG_DIR
from redkit.logger import setup_logger
from redkit.ai_agent import AIAgent

# Initialize RedKit components
redkit_logger = setup_logger()
redkit_config = load_config()

# Adjust path to plugins - assuming redkit/plugins structure
package_root = Path(__file__).parent / 'redkit'
plugin_dir = package_root / 'plugins'
redkit_plugin_manager = PluginManager(plugin_dir=plugin_dir)
redkit_config = redkit_plugin_manager.discover_plugins(redkit_config)
save_config(redkit_config)

redkit_ai_agent = AIAgent(plugin_manager=redkit_plugin_manager)

def get_tool_names():
    return list(redkit_plugin_manager.get_tools().keys())

def validate_target(target: str) -> dict:
    """Validates if the target is a valid IP address or URL."""
    try:
        ipaddress.ip_address(target)
        return {"status": "success", "type": "ip", "value": target}
    except ValueError:
        pass

    try:
        result = urlparse(target)
        if all([result.scheme, result.netloc]):
            return {"status": "success", "type": "url", "value": target}
    except ValueError:
        pass

    return {"status": "error", "message": "Invalid target: Must be a valid IP or URL."}

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

def run_redkit_tool(tool_name, target):
    """Runs a RedKit tool and returns the output."""
    # Use sys.executable to ensure it works on both Windows and Linux
    command = [sys.executable, "-m", "redkit.redkit", tool_name, "--target", target]

    try:
        redkit_logger.info(f"Running tool {tool_name} on {target}")
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        return result.stdout
    except subprocess.CalledProcessError as e:
        redkit_logger.error(f"Error running tool {tool_name}: {e.stderr}")
        return f"Error running tool: {e}\n{e.stderr}"
    except Exception as e:
        redkit_logger.error(f"Unexpected error: {str(e)}")
        return f"Error: {str(e)}"

@app.route("/", methods=["GET", "POST"])
def index():
    tool_output = session.pop('tool_output', None)
    if request.method == "POST":
        target = request.form.get("target")

        if not target:
            flash("Target is required.", "danger")
            return redirect(url_for("index"))

        validation_result = validate_target(target)

        if validation_result["status"] == "error":
            flash(validation_result["message"], "danger")
            session.pop('target', None)
        else:
            flash(f"Target accepted: {validation_result['value']}", "success")
            session['target'] = validation_result['value']
            redkit_logger.info(f"New target set: {validation_result['value']}")
        
        return redirect(url_for("index"))

    tools = get_tool_names()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return render_template("index.html", tools=tools, tool_output=tool_output, now=now)

@app.route("/run_tool", methods=["POST"])
def run_tool():
    target = session.get('target')
    if not target:
        flash("Target not set. Please validate a target first.", "danger")
        return redirect(url_for('index'))

    tool_name = request.form.get("tool")
    if not tool_name:
        flash("Please select a tool to run.", "danger")
        return redirect(url_for("index"))

    tool_output = run_redkit_tool(tool_name, target)
    session['tool_output'] = tool_output
    return redirect(url_for('index'))

import psutil

@app.route("/system_stats")
def system_stats():
    try:
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory().percent
        disk = psutil.disk_usage('/').percent
        return jsonify({
            "cpu": cpu,
            "memory": memory,
            "disk": disk,
            "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S")
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/logs")
def get_logs():
    try:
        log_file = LOG_DIR / 'redkit.log'
        logs = []
        if log_file.exists():
            with open(log_file, "r") as f:
                logs = [line.strip() for line in f.readlines()[-50:]]
        
        # Also include activity.log if it exists in current dir
        activity_log = Path("activity.log")
        if activity_log.exists():
            with open(activity_log, "r") as f:
                activity_logs = [line.strip() for line in f.readlines()[-50:]]
                logs.extend(activity_logs)
        
        if not logs:
            return jsonify({"logs": ["No logs available yet. System is initialized."]})
            
        # Sort logs by timestamp if possible, or just return them
        return jsonify({"logs": sorted(logs)[-50:] if logs else []})
    except Exception as e:
        return jsonify({"logs": [f"Error reading logs: {str(e)}"]})

@app.route("/clear_logs", methods=["POST"])
def clear_logs():
    try:
        log_file = LOG_DIR / 'redkit.log'
        if log_file.exists():
            with open(log_file, "w") as f:
                f.write(f"{datetime.now()} - Log cleared by user\n")
        
        activity_log = Path("activity.log")
        if activity_log.exists():
            with open(activity_log, "w") as f:
                f.write(f"{datetime.now()} - Log cleared by user\n")
                
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/run_ai_objective", methods=["POST"])
def run_ai_objective():
    data = request.get_json()
    objective = data.get("objective")

    if not objective:
        return jsonify({"status": "error", "message": "Objective is required"}), 400

    redkit_logger.info(f"Received AI objective: {objective}")
    try:
        result = redkit_ai_agent.execute_objective(objective)
        return jsonify(result)
    except Exception as e:
        redkit_logger.error(f"Error executing AI objective: {e}", exc_info=True)
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)
