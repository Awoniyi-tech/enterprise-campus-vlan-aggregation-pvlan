import requests
import time
import sys
import os

GNS3_URL = "http://127.0.0.1:3088/v2"
PROJECT_NAME = "HCIP_Adv_VLAN_Lab4"
CUSTOM_PROJECT_PATH = r"C:\Users\User\Desktop\LABO\Advanced Routing & Switching\LAB 4 Advanced VLAN Technologies\HCIP_Adv_VLAN_Lab4"

def get_templates():
    r = requests.get(f"{GNS3_URL}/templates")
    r.raise_for_status()
    return r.json()

def create_project(name, custom_path=None):
    r = requests.get(f"{GNS3_URL}/projects")
    r.raise_for_status()
    for p in r.json():
        if p['name'] == name:
            project_id = p['project_id']
            requests.post(f"{GNS3_URL}/projects/{project_id}/open")
            # Clear existing links, nodes, drawings
            l_res = requests.get(f"{GNS3_URL}/projects/{project_id}/links")
            if l_res.status_code == 200:
                for lk in l_res.json():
                    requests.delete(f"{GNS3_URL}/projects/{project_id}/links/{lk['link_id']}")
            n_res = requests.get(f"{GNS3_URL}/projects/{project_id}/nodes")
            if n_res.status_code == 200:
                for nd in n_res.json():
                    requests.delete(f"{GNS3_URL}/projects/{project_id}/nodes/{nd['node_id']}")
            d_res = requests.get(f"{GNS3_URL}/projects/{project_id}/drawings")
            if d_res.status_code == 200:
                for dw in d_res.json():
                    requests.delete(f"{GNS3_URL}/projects/{project_id}/drawings/{dw['drawing_id']}")
            return project_id

    payload = {"name": name}
    if custom_path:
        payload["path"] = custom_path.replace("\\", "/")
    r = requests.post(f"{GNS3_URL}/projects", json=payload)
    r.raise_for_status()
    project_id = r.json()['project_id']
    requests.post(f"{GNS3_URL}/projects/{project_id}/open")
    return project_id

def create_node(project_id, name, template_id, x, y):
    data = {"name": name, "x": x, "y": y}
    r = requests.post(f"{GNS3_URL}/projects/{project_id}/templates/{template_id}", json=data)
    if r.status_code == 404:
        r = requests.post(f"{GNS3_URL}/projects/{project_id}/nodes", json={"name": name, "template_id": template_id, "x": x, "y": y})
    r.raise_for_status()
    return r.json()['node_id']

def create_link(project_id, node1_id, port1, node2_id, port2):
    def parse_port(port_str):
        adapter, port = map(int, port_str.split('/'))
        return adapter, port

    a1, p1 = parse_port(port1)
    a2, p2 = parse_port(port2)

    data = {
        "nodes": [
            {"node_id": node1_id, "adapter_number": a1, "port_number": p1},
            {"node_id": node2_id, "adapter_number": a2, "port_number": p2}
        ]
    }
    r = requests.post(f"{GNS3_URL}/projects/{project_id}/links", json=data)
    r.raise_for_status()

def add_label(project_id, text, x, y, font_size=11, color="#e2e8f0", bg_color=None, border_color="#94a3b8", bold=False):
    padding_x = 6
    padding_y = 4
    char_width = font_size * 0.62
    width = int(len(text) * char_width + padding_x * 2)
    height = int(font_size * 1.45 + padding_y * 2)
    weight = "bold" if bold else "normal"

    bg_rect = ""
    if bg_color:
        bg_rect = f'<rect x="1" y="1" width="{width-2}" height="{height-2}" fill="{bg_color}" rx="4" ry="4" stroke="{border_color}" stroke-width="1.5" />'

    svg = (
        f'<svg width="{width}" height="{height}">'
        f'{bg_rect}'
        f'<text x="{padding_x}" y="{int(font_size * 1.1) + padding_y}" '
        f'font-family="Arial, sans-serif" font-size="{font_size}" font-weight="{weight}" fill="{color}">'
        f'{text}'
        f'</text></svg>'
    )
    data = {
        "x": int(x),
        "y": int(y),
        "z": 1,
        "svg": svg
    }
    requests.post(f"{GNS3_URL}/projects/{project_id}/drawings", json=data)

def add_callout_box(project_id, line1, line2, x, y):
    # Matches Huawei's soft yellow callout box next to S3 with left pointer arrow
    svg = (
        f'<svg width="245" height="52">'
        f'<polygon points="0,16 14,10 14,22" fill="#f0c36d" />'
        f'<rect x="14" y="2" width="228" height="48" rx="4" ry="4" fill="#fff8c5" stroke="#f0c36d" stroke-width="1.5" />'
        f'<text x="24" y="21" font-family="Arial, sans-serif" font-size="12" font-weight="bold" fill="#e86f51">{line1}</text>'
        f'<text x="24" y="40" font-family="Arial, sans-serif" font-size="11" font-weight="normal" fill="#b45309">{line2}</text>'
        f'</svg>'
    )
    requests.post(f"{GNS3_URL}/projects/{project_id}/drawings", json={"x": int(x), "y": int(y), "z": 1, "svg": svg})

def add_box(project_id, x, y, width, height, stroke_color="#29b6f6", fill_color="#38bdf8", fill_opacity="0.06", stroke_dash="none", stroke_width=2):
    dash_attr = f'stroke-dasharray="{stroke_dash}"' if stroke_dash != "none" else ""
    svg = (
        f'<svg width="{width}" height="{height}">'
        f'<rect x="1" y="1" width="{width-2}" height="{height-2}" fill="{fill_color}" fill-opacity="{fill_opacity}" '
        f'stroke="{stroke_color}" stroke-width="{stroke_width}" {dash_attr} rx="12" ry="12" />'
        f'</svg>'
    )
    data = {
        "x": int(x),
        "y": int(y),
        "z": 0,
        "svg": svg
    }
    requests.post(f"{GNS3_URL}/projects/{project_id}/drawings", json=data)

def draw_topology_annotations(project_id):
    # Matches Huawei Figure 4-1 exact layout, colors, and clean dark-mode readability
    # Palette:
    #   Box border: #29b6f6 (Huawei cyan-blue)
    #   Sub-VLAN fill: #38bdf8 @ 0.05 opacity | MUX-VLAN fill: #38bdf8 @ 0.13 opacity
    #   VLAN Titles: #f27c63 (Huawei coral-salmon)
    #   Port Labels: #e2e8f0 (crisp light slate)
    #   IP Addresses: #7dd3fc (crisp sky cyan)

    # S3 Yellow Callout Box (right next to S3 at x=-240, y=-220)
    add_callout_box(project_id, "VLANIF 100  172.16.1.254/24", "VLANIF 200  172.16.200.33/24", -175, -225)

    # S3 <-> S1 Vertical Link Labels
    add_label(project_id, "GE0/0/1 (e0/1)", -350, -165, font_size=10, color="#e2e8f0")
    add_label(project_id, "GE0/0/12 (e0/3)", -358, -70, font_size=10, color="#e2e8f0")

    # S1 <-> S2 Horizontal Link Labels & Principal VLAN 200
    add_label(project_id, "GE0/0/10 (e0/0)", -175, -50, font_size=10, color="#e2e8f0")
    add_label(project_id, "Principal VLAN 200", 25, -80, font_size=13, color="#f27c63", bold=True)
    add_label(project_id, "GE0/0/10 (e0/0)", 125, -50, font_size=10, color="#e2e8f0")

    # 4 Service Regions (Matching Huawei Figure 4-1 Boxes)
    # Box 1: Sub-VLAN 10 (R1)
    add_box(project_id, -445, 0, 195, 260, stroke_color="#29b6f6", fill_color="#38bdf8", fill_opacity="0.05", stroke_width=2)
    add_label(project_id, "GE0/0/1 (e0/1)", -370, 15, font_size=10, color="#e2e8f0")
    add_label(project_id, "GE0/0/3 (e0/0)", -438, 100, font_size=10, color="#e2e8f0")
    add_label(project_id, "172.16.1.10/24", -438, 118, font_size=10, color="#7dd3fc", bold=True)
    add_label(project_id, "Sub-VLAN 10", -395, 228, font_size=12, color="#f27c63", bold=True)

    # Box 2: Sub-VLAN 20 (R2)
    add_box(project_id, -230, 0, 195, 260, stroke_color="#29b6f6", fill_color="#38bdf8", fill_opacity="0.05", stroke_width=2)
    add_label(project_id, "GE0/0/2 (e0/2)", -195, 15, font_size=10, color="#e2e8f0")
    add_label(project_id, "GE0/0/4 (e0/0)", -148, 100, font_size=10, color="#e2e8f0")
    add_label(project_id, "172.16.1.20/24", -148, 118, font_size=10, color="#7dd3fc", bold=True)
    add_label(project_id, "Sub-VLAN 20", -180, 228, font_size=12, color="#f27c63", bold=True)

    # Box 3: Group VLAN 201 (R3)
    add_box(project_id, 35, 0, 195, 260, stroke_color="#29b6f6", fill_color="#38bdf8", fill_opacity="0.13", stroke_width=2)
    add_label(project_id, "GE0/0/3 (e0/1)", 110, 15, font_size=10, color="#e2e8f0")
    add_label(project_id, "GE0/0/5 (e0/0)", 42, 100, font_size=10, color="#e2e8f0")
    add_label(project_id, "172.16.200.3/24", 42, 118, font_size=10, color="#7dd3fc", bold=True)
    add_label(project_id, "Group VLAN 201", 75, 228, font_size=12, color="#f27c63", bold=True)

    # Box 4: Separate VLAN 202 (R4)
    add_box(project_id, 250, 0, 195, 260, stroke_color="#29b6f6", fill_color="#38bdf8", fill_opacity="0.13", stroke_width=2)
    add_label(project_id, "GE0/0/4 (e0/2)", 285, 15, font_size=10, color="#e2e8f0")
    add_label(project_id, "GE0/0/5 (e0/0)", 325, 100, font_size=10, color="#e2e8f0")
    add_label(project_id, "172.16.200.4/24", 325, 118, font_size=10, color="#7dd3fc", bold=True)
    add_label(project_id, "Separate VLAN 202", 282, 228, font_size=12, color="#f27c63", bold=True)

def main():
    print(f"Connecting to GNS3 at {GNS3_URL}...")
    try:
        templates = get_templates()
    except Exception as e:
        print(f"Error: Unable to connect to GNS3 ({e}). Please ensure GNS3 is running.")
        sys.exit(1)

    l2_template_id = None
    l3_template_id = None

    for t in templates:
        if t.get('template_type') == 'iou' and ('l2' in t['name'].lower() or 'switch' in t['name'].lower()):
            l2_template_id = t['template_id']
            print(f"Selected IOU Switch template: {t['name']}")
            break

    for t in templates:
        if t.get('template_type') == 'iou' and ('l3' in t['name'].lower() or 'router' in t['name'].lower()):
            l3_template_id = t['template_id']
            print(f"Selected IOU Router template: {t['name']}")
            break

    if not l2_template_id or not l3_template_id:
        print("Error: Required IOU templates not found in GNS3.")
        sys.exit(1)

    print(f"Creating project '{PROJECT_NAME}' in '{CUSTOM_PROJECT_PATH}'...")
    project_id = create_project(PROJECT_NAME, CUSTOM_PROJECT_PATH)
    print(f"Project ID: {project_id}")

    # Spawning nodes strictly matching Huawei Figure 4-1:
    # S3 directly vertically above S1!
    print("Spawning nodes strictly matching Huawei Figure 4-1...")
    s3_id = create_node(project_id, "S3", l2_template_id, -240, -220)
    s1_id = create_node(project_id, "S1", l2_template_id, -240, -40)
    s2_id = create_node(project_id, "S2", l2_template_id, 240, -40)

    r1_id = create_node(project_id, "R1", l3_template_id, -350, 170)
    r2_id = create_node(project_id, "R2", l3_template_id, -130, 170)
    r3_id = create_node(project_id, "R3", l3_template_id, 130, 170)
    r4_id = create_node(project_id, "R4", l3_template_id, 350, 170)

    # Cabling matching Figure 4-1:
    print("Cabling devices...")
    create_link(project_id, s1_id, "0/3", s3_id, "0/1")
    create_link(project_id, s1_id, "0/0", s2_id, "0/0")
    create_link(project_id, s1_id, "0/1", r1_id, "0/0")
    create_link(project_id, s1_id, "0/2", r2_id, "0/0")
    create_link(project_id, s2_id, "0/1", r3_id, "0/0")
    create_link(project_id, s2_id, "0/2", r4_id, "0/0")

    print("Drawing Figure 4-1 boxes, callouts, and labels...")
    draw_topology_annotations(project_id)

    print("Starting all 7 virtual nodes...")
    requests.post(f"{GNS3_URL}/projects/{project_id}/nodes/start")

    print("\n[SUCCESS] Lab 4 topology successfully created, cabled, and labeled!")
    print(f"Topology is ready in project: {PROJECT_NAME}")
    print(f"File location: {CUSTOM_PROJECT_PATH}")

if __name__ == "__main__":
    main()
