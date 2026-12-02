import telnetlib
import time
import requests
import sys

GNS3_URL = "http://127.0.0.1:3088/v2"
PROJECT_NAME = "HCIP_Adv_VLAN_Lab4"

def get_project_id():
    r = requests.get(f"{GNS3_URL}/projects")
    r.raise_for_status()
    for p in r.json():
        if p['name'] == PROJECT_NAME:
            return p['project_id']
    return None

def get_nodes(project_id):
    r = requests.get(f"{GNS3_URL}/projects/{project_id}/nodes")
    r.raise_for_status()
    return r.json()

def configure_node(node_name, console_host, console_port, commands):
    print(f"[*] Configuring {node_name} on {console_host}:{console_port}...")
    try:
        tn = telnetlib.Telnet(console_host, console_port, timeout=15)
        tn.write(b"\r\n")
        time.sleep(1)

        tn.write(b"enable\r\n")
        time.sleep(1)
        tn.write(b"configure terminal\r\n")
        time.sleep(1)

        for cmd in commands:
            tn.write(cmd.encode('ascii') + b"\r\n")
            time.sleep(0.3)

        tn.write(b"end\r\n")
        time.sleep(1)
        tn.write(b"write memory\r\n")
        time.sleep(2)

        tn.close()
        print(f"[+] Successfully configured and saved {node_name}!")
    except Exception as e:
        print(f"[-] Failed to configure {node_name}: {e}")

def main():
    print(f"Fetching project '{PROJECT_NAME}' from GNS3...")
    project_id = get_project_id()
    if not project_id:
        print(f"Error: Project '{PROJECT_NAME}' not found. Please run setup_gns3.py first.")
        sys.exit(1)

    nodes = get_nodes(project_id)
    node_map = {n['name']: (n.get('console_host', '127.0.0.1'), n.get('console')) for n in nodes if n.get('console')}

    configs = {
        "S1": [
            "hostname S1",
            "no ip domain-lookup",
            "vtp mode transparent",
            "vlan 10",
            " private-vlan community",
            "vlan 20",
            " private-vlan community",
            "vlan 100",
            " private-vlan primary",
            " private-vlan association 10,20",
            "vlan 200",
            "exit",
            "interface Ethernet0/1",
            " no switchport access vlan 10",
            " switchport mode private-vlan host",
            " switchport private-vlan host-association 100 10",
            " no shutdown",
            "interface Ethernet0/2",
            " no switchport access vlan 20",
            " switchport mode private-vlan host",
            " switchport private-vlan host-association 100 20",
            " no shutdown",
            "interface Ethernet0/0",
            " switchport mode access",
            " switchport access vlan 200",
            " no shutdown",
            "interface Ethernet0/3",
            " switchport trunk encapsulation dot1q",
            " switchport mode trunk",
            " switchport trunk allowed vlan 10,20,100,200",
            " no shutdown"
        ],
        "S2": [
            "hostname S2",
            "no ip domain-lookup",
            "vtp mode transparent",
            "vlan 201",
            " private-vlan community",
            "vlan 202",
            " private-vlan isolated",
            "vlan 200",
            " private-vlan primary",
            " private-vlan association 201,202",
            "exit",
            "interface Ethernet0/0",
            " switchport mode private-vlan promiscuous",
            " switchport private-vlan mapping 200 201,202",
            " no shutdown",
            "interface Ethernet0/1",
            " switchport mode private-vlan host",
            " switchport private-vlan host-association 200 201",
            " no shutdown",
            "interface Ethernet0/2",
            " switchport mode private-vlan host",
            " switchport private-vlan host-association 200 202",
            " no shutdown"
        ],
        "S3": [
            "hostname S3",
            "no ip domain-lookup",
            "ip routing",
            "vtp mode transparent",
            "vlan 10",
            " private-vlan community",
            "vlan 20",
            " private-vlan community",
            "vlan 100",
            " private-vlan primary",
            " private-vlan association 10,20",
            "vlan 200",
            "exit",
            "interface Ethernet0/1",
            " switchport trunk encapsulation dot1q",
            " switchport mode trunk",
            " switchport trunk allowed vlan 10,20,100,200",
            " no shutdown",
            "interface Vlan100",
            " ip address 172.16.1.254 255.255.255.0",
            " private-vlan mapping 10,20",
            " no ip redirects",
            " ip proxy-arp",
            " ip local-proxy-arp",
            " no shutdown",
            "interface Vlan200",
            " ip address 172.16.200.33 255.255.255.0",
            " no shutdown"
        ],
        "R1": [
            "hostname R1",
            "no ip domain-lookup",
            "interface Ethernet0/0",
            " no switchport",
            " ip address 172.16.1.10 255.255.255.0",
            " no shutdown",
            "ip route 172.16.200.0 255.255.255.0 172.16.1.254"
        ],
        "R2": [
            "hostname R2",
            "no ip domain-lookup",
            "interface Ethernet0/0",
            " no switchport",
            " ip address 172.16.1.20 255.255.255.0",
            " no shutdown",
            "ip route 172.16.200.0 255.255.255.0 172.16.1.254"
        ],
        "R3": [
            "hostname R3",
            "no ip domain-lookup",
            "interface Ethernet0/0",
            " no switchport",
            " ip address 172.16.200.3 255.255.255.0",
            " no shutdown",
            "ip route 172.16.1.0 255.255.255.0 172.16.200.33"
        ],
        "R4": [
            "hostname R4",
            "no ip domain-lookup",
            "interface Ethernet0/0",
            " no switchport",
            " ip address 172.16.200.4 255.255.255.0",
            " no shutdown",
            "ip route 172.16.1.0 255.255.255.0 172.16.200.33"
        ]
    }

    target_nodes = ["S1", "S2", "S3", "R1", "R2", "R3", "R4"]
    for name in target_nodes:
        if name in node_map and node_map[name][1]:
            host, port = node_map[name]
            configure_node(name, host, port, configs[name])

    print("\n[ALL NODES CONFIGURED SUCCESSFULLY]")

if __name__ == "__main__":
    main()
