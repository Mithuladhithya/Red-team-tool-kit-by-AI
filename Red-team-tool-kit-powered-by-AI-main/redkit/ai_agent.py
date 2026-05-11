import logging
from .config import load_config
from .logger import setup_logger

logger = logging.getLogger(__name__)

class AIAgent:
    def __init__(self, plugin_manager):
        self.plugin_manager = plugin_manager
        self.config = load_config()
        logger.info("AI Agent initialized.")

    def execute_objective(self, objective):
        """Executes an AI-driven objective by planning and running tools."""
        logger.info(f"Executing objective: {objective}")
        plan_data = self._interact_with_llm(objective)
        plan = plan_data.get("plan", [])

        if not plan:
            return {"status": "failed", "message": "LLM did not return a plan", "results": []}

        results = []
        for step in plan:
            plugin_name = step.get("plugin")
            args = step.get("args", {})
            target = args.get("target")

            tool = self.plugin_manager.get_tools().get(plugin_name)
            if not tool:
                results.append({
                    "plugin": plugin_name,
                    "status": "error",
                    "message": f"Plugin {plugin_name} not found."
                })
                continue

            try:
                # Prepare arguments for the tool run method
                # Assuming tool.run(mode='run', args=[target], config=self.config, logger=logger)
                # Based on main.py logic
                tool_args = [target] if target else []
                tool_output = tool.run(mode='run', args=tool_args, config=self.config, logger=logger)
                
                results.append({
                    "plugin": plugin_name,
                    "status": "success",
                    "result": {"output": tool_output} if isinstance(tool_output, str) else tool_output
                })
            except Exception as e:
                logger.error(f"Error executing plugin {plugin_name}: {e}")
                results.append({
                    "plugin": plugin_name,
                    "status": "error",
                    "message": str(e)
                })

        return {
            "status": "completed",
            "objective": objective,
            "results": results
        }

    def _interact_with_llm(self, objective):
        """
        Simulates interaction with an LLM to generate a plan.
        In a real implementation, this would call an external AI API.
        """
        objective_lower = objective.lower()
        plan = []

        if "scan" in objective_lower or "network" in objective_lower:
            plan.append({"plugin": "nmap_tool", "args": {"target": "127.0.0.1"}})
        elif "sql" in objective_lower or "injection" in objective_lower:
            plan.append({"plugin": "sqlmap_tool", "args": {"target": "127.0.0.1"}})
        elif "echo" in objective_lower:
            plan.append({"plugin": "echo_tool", "args": {"target": "Hello World"}})
        else:
            # Default fallback
            plan.append({"plugin": "echo_tool", "args": {"target": "Objective not fully understood, echoing back."}})

        return {"plan": plan}

    def _extract_and_validate_target(self, objective):
        # Placeholder for target extraction logic seen in pyc
        return "127.0.0.1"

    def generate_report(self, objective, results):
        # Placeholder for report generation logic seen in pyc
        return f"Report for {objective}: {len(results)} steps executed."
