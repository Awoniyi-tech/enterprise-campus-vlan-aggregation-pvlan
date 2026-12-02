import telnetlib
import time
import requests
import sys

GNS3_URL = "http://127.0.0.1:3088/v2"
PROJECT_NAME = "HCIP_Adv_VLAN_Lab4"

def get_nodes():
    r = requests.get(f"{GNS3_URL}/projects")
    r.raise_for_status()
    project_id = None
    for p in r.json():
        if p['name'] == PROJECT_NAME:
            project_id = p['project_id']
            break
    if not project_id:
        print(f"Error: Project '{PROJECT_NAME}' not found.")
        sys.exit(1)

    r = requests.get(f"{GNS3_URL}/projects/{project_id}/nodes")
    r.raise_for_status()
    return {n['name']: (n.get('console_host', '127.0.0.1'), n.get('console')) for n in r.json() if n.get('console')}

def run_commands_on_node(name, host, port, cmd_list):
    print(f"\n=======================================================")
    print(f"               NODE: {name} ({host}:{port})")
    print(f"=======================================================")
    try:
        tn = telnetlib.Telnet(host, port, timeout=12)
        tn.write(b"\r\n\r\n")
        time.sleep(0.5)
        tn.write(b"terminal length 0\r\n")
        time.sleep(0.5)
        tn.read_very_eager()

        for cmd in cmd_list:
            print(f"\n>>> Running: {cmd}")
            tn.write(cmd.encode('ascii') + b"\r\n")
            wait_sec = 4.0 if cmd.startswith("ping") else 1.0
            time.sleep(wait_sec)
            output = tn.read_very_eager().decode('ascii', errors='ignore')
            print(output.strip())

        tn.close()
    except Exception as e:
        print(f"[-] Error communicating with {name}: {e}")

def main():
    print(f"=== Starting Comprehensive Live Verification for {PROJECT_NAME} ===")
    node_map = get_nodes()

    # 1. Verify S3 Super-VLAN and Gateway Connectivity to R1 & R2
    print("\n--- 1. Checking S3 Super-VLAN (Vlan100), Private-VLAN Mapping & Gateway Pings ---")
    if "S3" in node_map:
        host, port = node_map["S3"]
        run_commands_on_node("S3", host, port, [
            "show vlan private-vlan",
            "show ip interface brief | include Vlan",
            "ping 172.16.1.10 repeat 3 timeout 1",
            "ping 172.16.1.20 repeat 3 timeout 1"
        ])

    # 2. Verify Inter-Sub-VLAN Proxy ARP Communication (R1 <-> R2)
    print("\n--- 2. Checking Inter-Sub-VLAN Communication & Proxy ARP (R1 & R2) ---")
    if "R1" in node_map:
        host, port = node_map["R1"]
        run_commands_on_node("R1", host, port, [
            "ping 172.16.1.20 repeat 3 timeout 1",
            "show ip arp"
        ])
    if "R2" in node_map:
        host, port = node_map["R2"]
        run_commands_on_node("R2", host, port, [
            "ping 172.16.1.10 repeat 3 timeout 1",
            "show ip arp"
        ])

    # 3. Verify S2 MUX VLAN (Private VLAN) Mapping
    print("\n--- 3. Checking S2 MUX VLAN (Private VLAN) Configuration ---")
    if "S2" in node_map:
        host, port = node_map["S2"]
        run_commands_on_node("S2", host, port, [
            "show vlan private-vlan"
        ])

    # 4. Verify MUX VLAN Group & Separate Isolation Behavior (R3 & R4)
    print("\n--- 4. Checking MUX VLAN Group & Separate Isolation (R3 & R4) ---")
    if "R3" in node_map:
        host, port = node_map["R3"]
        run_commands_on_node("R3", host, port, [
            "ping 172.16.1.10 repeat 3 timeout 1",
            "ping 172.16.200.4 repeat 3 timeout 1"
        ])
    if "R4" in node_map:
        host, port = node_map["R4"]
        run_commands_on_node("R4", host, port, [
            "ping 172.16.1.10 repeat 3 timeout 1",
            "ping 172.16.200.3 repeat 3 timeout 1"
        ])

    # 5. Verify External Access into Group & Separate VLANs (R1)
    print("\n--- 5. Checking External Communication to MUX VLANs (R1 -> R3 & R4) ---")
    if "R1" in node_map:
        host, port = node_map["R1"]
        run_commands_on_node("R1", host, port, [
            "ping 172.16.200.3 repeat 3 timeout 1",
            "ping 172.16.200.4 repeat 3 timeout 1"
        ])

    print("\n=======================================================")
    print("      LIVE VERIFICATION EXECUTION COMPLETE")
    print("=======================================================")

if __name__ == "__main__":
    main()
