#!/usr/bin/env python3
"""
Fxcloud Broker Configuration Helper
Interactive setup tool for configuring broker endpoints and credentials.
"""

import os
import sys
from pathlib import Path


def read_current_env():
    """Read existing .env file values."""
    env = {}
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip('"').strip("'")
    return env


def write_env(env):
    """Write environment to .env file."""
    env_path = Path(__file__).parent / ".env"
    lines = []
    
    # Preserve existing comments and structure
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.strip().startswith("#"):
                lines.append(line)
                continue
            if not line.strip():
                lines.append("")
                continue
            if "=" in line:
                key = line.split("=", 1)[0].strip()
                if key in env:
                    lines.append(f"{key}={env[key]}")
                else:
                    lines.append(line)
    else:
        # Create new file with all keys
        for key in sorted(env.keys()):
            lines.append(f"{key}={env[key]}")
    
    env_path.write_text("\n".join(lines) + "\n")
    print(f"✓ Saved configuration to {env_path}")


def prompt(message, default="", masked=False):
    """Prompt user for input with optional default."""
    prompt_text = f"{message}"
    if default:
        prompt_text += f" [{default}]"
    prompt_text += ": "
    
    if masked:
        import getpass
        value = getpass.getpass(prompt_text)
    else:
        value = input(prompt_text)
    
    return value.strip() or default


def setup_broker(env, broker_name):
    """Interactive setup for a broker."""
    print(f"\n{'='*50}")
    print(f"Configuring {broker_name} Broker")
    print('='*50)
    
    broker_upper = broker_name.upper()
    
    if broker_name == "MT5":
        print("\nMT5 can connect via:")
        print("  1. Local Terminal (if MetaTrader 5 is installed on this VPS)")
        print("  2. Remote Endpoint (if your broker provides an API)")
        
        choice = prompt("Select method (1 or 2, or leave blank to skip)", "1")
        
        if choice == "2":
            endpoint = prompt("API Endpoint URL")
            if endpoint:
                env[f"{broker_upper}_BALANCE_ENDPOINT"] = endpoint
                env[f"{broker_upper}_BALANCE_TOKEN"] = prompt("API Token/Key")
                env[f"{broker_upper}_BALANCE_USERNAME"] = prompt("API Username (optional)")
                env[f"{broker_upper}_BALANCE_PASSWORD"] = prompt("API Password (optional)", masked=True)
                env[f"{broker_upper}_BALANCE_SECRET"] = prompt("API Secret (optional)")
                print("✓ MT5 remote endpoint configured")
            else:
                print("⊘ MT5 configuration skipped")
        else:
            print("ℹ Using local MT5 terminal (no configuration needed if installed)")
    
    elif broker_name == "Exness":
        print("\nExness requires remote API configuration.")
        print("Get your API credentials from: https://developers.exness.io/")
        
        endpoint = prompt("API Endpoint (e.g., https://api.exnessapi.com/v1/accounts/balance)")
        if endpoint:
            env[f"{broker_upper}_BALANCE_ENDPOINT"] = endpoint
            env[f"{broker_upper}_BALANCE_TOKEN"] = prompt("API Token/Key", masked=True)
            env[f"{broker_upper}_BALANCE_USERNAME"] = prompt("API Username (optional)")
            env[f"{broker_upper}_BALANCE_PASSWORD"] = prompt("API Password (optional)", masked=True)
            env[f"{broker_upper}_BALANCE_SECRET"] = prompt("API Secret (optional)")
            print("✓ Exness endpoint configured")
        else:
            print("⊘ Exness configuration skipped")
    
    elif broker_name == "OANDA":
        print("\nOANDA requires REST API configuration.")
        print("Get your token from: https://developer.oanda.com/")
        
        account_id = prompt("Account ID (e.g., 123-45-6789)")
        if account_id:
            env["OANDA_ACCOUNT_ID"] = account_id
            env["OANDA_TOKEN"] = prompt("API Token", masked=True)
            env["OANDA_ENV"] = prompt("Environment (practice or live)", "practice")
            print("✓ OANDA configured")
        else:
            print("⊘ OANDA configuration skipped")


def main():
    """Main setup wizard."""
    print("\n" + "="*50)
    print("Fxcloud Broker Configuration Helper")
    print("="*50)
    
    # Load existing config
    env = read_current_env()
    
    # Ask which brokers to configure
    print("\nWhich brokers do you want to configure?")
    brokers = ["MT5", "Exness", "OANDA"]
    
    for broker in brokers:
        configure = prompt(f"Configure {broker}? (y/n)", "n").lower()
        if configure in ["y", "yes"]:
            setup_broker(env, broker)
    
    # Save configuration
    save = prompt("\nSave configuration to .env? (y/n)", "y").lower()
    if save in ["y", "yes"]:
        write_env(env)
        print("\n✓ Configuration complete!")
        print("Next steps:")
        print("  1. Start the server: powershell -ExecutionPolicy Bypass -File start-vps.ps1")
        print("  2. Open dashboard: http://localhost:8080")
        print("  3. Add a broker account and test the connection")
    else:
        print("✗ Configuration not saved")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSetup cancelled.")
        sys.exit(1)
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)
