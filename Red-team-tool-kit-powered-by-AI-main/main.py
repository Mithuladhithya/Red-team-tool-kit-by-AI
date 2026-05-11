import logging
from logging.handlers import RotatingFileHandler
from redkit.plugin_manager import PluginManager
from redkit.config import load_config
from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich.panel import Panel
from rich.rule import Rule
from rich.status import Status

def setup_logging():
    """Sets up a rotating log file."""
    handler = RotatingFileHandler("activity.log", maxBytes=10000, backupCount=1)
    handler.setFormatter(logging.Formatter("%(asctime)s - %(message)s"))
    logging.getLogger().addHandler(handler)
    logging.getLogger().setLevel(logging.INFO)

def generate_report(objective: str, results: list) -> str:
    """Generates a summary report from the results of the execution."""
    console = Console(record=True, width=120)
    table = Table(show_header=True, header_style="bold magenta", title=f"Scan Report for: {objective}")
    table.add_column("Plugin", style="dim", width=25)
    table.add_column("Status", width=10)
    table.add_column("Output", style="cyan")

    for result in results:
        status = result['status'].upper()
        color = {"SUCCESS": "green", "ERROR": "red"}.get(status, "white")
        
        output = result.get('output', 'No output captured.')
        if status == 'ERROR':
            output = result.get('message', 'An unknown error occurred.')

        table.add_row(
            result['plugin'],
            f"[{color}]{status}[/{color}]",
            output
        )

    console.print(Panel(table, title="[bold green]Execution Report[/bold green]", border_style="green"))
    return console.export_text()

def execute_tools(plugin_manager: PluginManager, selected_tools: list, target: str):
    """Executes the selected tools."""
    results = []
    console = Console()
    logger = logging.getLogger()
    config = load_config()
    nmap_xml_path = None

    console.print(Rule("[bold yellow]Starting Tool Execution[/bold yellow]"))

    for plugin_name in selected_tools:
        tool = plugin_manager.get_tools().get(plugin_name)
        if not tool:
            results.append({"plugin": plugin_name, "status": "error", "message": "Plugin not found."})
            continue

        tool_target_type = getattr(tool, 'target_type', 'any')
        args = []
        output = ""
        run_tool = True

        if plugin_name == 'autonomous_pentest_tool':
            output = "AI functionality is disabled. Skipping autonomous pentest."
            run_tool = False

        if tool_target_type in ['ip', 'url', 'any']:
            if target:
                args = [target, "--batch"] if plugin_name == 'sqlmap_tool' else [target]
            else:
                output = f"This tool ({plugin_name}) requires a target (IP or URL), which was not provided."
                run_tool = False
        elif tool_target_type == 'file':
            output = "This tool requires a file path, which was not provided."
            run_tool = False
        elif tool_target_type == 'none':
            if plugin_name == 'netstat_tool':
                args = []
            elif plugin_name == 'tshark_tool':
                args = ["-D"] # List interfaces
            elif plugin_name == 'metasploit_tool':
                if nmap_xml_path:
                    args = [nmap_xml_path]
                else:
                    run_tool = False
                    output = "Metasploit automation requires a completed Nmap scan first. Nmap did not run or failed."
            elif plugin_name == 'caldera_tool':
                args = ["status"]
            else:
                args = []

        if run_tool:
            with Status(f"[bold green]Running {plugin_name}...[/bold green]", console=console) as status:
                logger.info(f"Executing plugin: {plugin_name} with args: {args}")
                try:
                    tool_output = tool.run(mode='run', args=args, config=config, logger=logger, console=console)
                    output = tool_output if isinstance(tool_output, str) else ""
                    
                    if plugin_name == 'nmap_tool' and tool_output:
                        nmap_xml_path = tool_output
                        output += f"\nNmap XML output path: {nmap_xml_path}"

                    results.append({"plugin": plugin_name, "status": "success", "output": output})
                    status.update(f"[bold green]{plugin_name} finished.[/bold green]")
                except Exception as e:
                    logger.error(f"Error executing plugin {plugin_name}: {e}", exc_info=True)
                    results.append({"plugin": plugin_name, "status": "error", "message": str(e)})
                    status.update(f"[bold red]Error in {plugin_name}.[/bold red]")
        else:
            results.append({"plugin": plugin_name, "status": "success", "output": output})
    
    console.print(Rule("[bold yellow]Execution Finished[/bold yellow]"))
    objective = f"Run tools {selected_tools} on target {target}"
    report = generate_report(objective, results)
    console.print(report)


def main():
    """Main function for the AI-powered Red Team toolkit."""
    setup_logging()
    
    console = Console()

    # Print ASCII art
    ascii_art = Text("""
      _  _
     / \\/ \\
    |  o o |
     \\_  _/
       \\/
    """, style="bold blue")
    console.print(Panel(ascii_art, title="[bold green]AI-Powered Red Team Toolkit[/bold green]", border_style="green"))
    console.print("-" * 40)

    plugin_manager = PluginManager(plugin_dir="redkit/plugins")
    plugin_manager.discover_plugins(load_config())

    tools = plugin_manager.get_tools()
    
    table = Table(title="Available Tools", border_style="blue")
    table.add_column("#", style="bold")
    table.add_column("Name", style="bold")
    table.add_column("Description")

    for i, (tool_name, tool) in enumerate(tools.items()):
        table.add_row(str(i+1), tool.name, tool.description)
    
    console.print(Panel(table, title="[bold blue]Tool Menu[/bold blue]", border_style="blue"))

    console.print(Rule("[bold magenta]Authorization[/bold magenta]"))
    auth = console.input("[bold]Enter authorization phrase: [/bold]").strip()
    if auth != "I_HAVE_AUTHORIZATION":
        logging.warning("Failed authorization attempt.")
        console.print("[bold red]Error: Invalid authorization phrase.[/bold red]")
        return

    console.print(Rule("[bold magenta]Tool Selection[/bold magenta]"))
    tool_choice = console.input("[bold]Enter the numbers of the tools to use (comma-separated), or 'all': [/bold]").strip().lower()

    selected_tools = []
    if tool_choice == 'all':
        selected_tools = tool_names
    else:
        try:
            indices = [int(i.strip()) - 1 for i in tool_choice.split(',')]
            tool_names = list(tools.keys())
            for i in indices:
                if 0 <= i < len(tool_names):
                    selected_tools.append(tool_names[i])
                else:
                    console.print(f"[bold red]Error: Invalid tool number {i+1}.[/bold red]")
                    return
        except ValueError:
            console.print("[bold red]Error: Invalid input. Please enter numbers separated by commas or 'all'.[/bold red]")
            return

    if not selected_tools:
        console.print("[bold red]Error: No tools selected.[/bold red]")
        return
    
    console.print(Rule("[bold magenta]Target[/bold magenta]"))
    target = console.input("[bold]Enter your target (IP or URL): [/bold]").strip()
    if not target and any(plugin_manager.get_tools().get(t).target_type != 'none' for t in selected_tools):
        console.print("[bold red]Error: Target cannot be empty for the selected tools.[/bold red]")
        return
        
    execute_tools(plugin_manager, selected_tools, target)

if __name__ == "__main__":
    main()
