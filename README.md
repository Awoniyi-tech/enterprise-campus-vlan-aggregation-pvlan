# Enterprise Campus VLAN Aggregation (Super-VLAN) & Private VLAN Micro-Segmentation

![Architecture](https://img.shields.io/badge/Architecture-RFC%203069%20Super--VLAN%20%2B%20RFC%205517%20PVLAN-0284c7?style=flat-square)
![Layer 2/3](https://img.shields.io/badge/Layer%202%2F3-Inter--Sub--VLAN%20Proxy%20ARP-0ea5e9?style=flat-square)
![Security](https://img.shields.io/badge/Micro--Segmentation-MUX%20VLAN%20%7C%20Private%20VLAN-6366f1?style=flat-square)
![Multi-Vendor](https://img.shields.io/badge/Multi--Vendor-Cisco%20IOS%20%7C%20Huawei%20VRP-f97316?style=flat-square)
![Automation](https://img.shields.io/badge/Automation-Python%20Zero--Touch%20API-22c55e?style=flat-square)

---

## 1. Executive Business Case & Architectural Overview

High-density enterprise campuses, multi-tenant data centers, and service provider colocation zones face two simultaneous Layer 2/Layer 3 design challenges:
1. **IPv4 Subnet Exhaustion:** Assigning a dedicated `/24` or `/26` IPv4 subnet (plus network, broadcast, and SVI gateway addresses) to every small departmental broadcast domain wastes 30–60% of scarce IPv4 address space.
2. **East–West Lateral Movement Risk:** Placing multiple partner, IoT, or kiosk endpoints inside a shared IPv4 subnet normally exposes them to unrestricted Layer 2 east–west communication unless micro-segmented at the access switch.

This project designs, automates, and validates a dual-tier campus switching architecture combining **RFC 3069 VLAN Aggregation (Super-VLAN)** and **RFC 5517 Private VLANs (Huawei MUX VLAN)**:

- **IPv4 Address Conservation via Super-VLAN Aggregation (`S1` + `S3`):**
  - Department endpoints `R1` (**Sub-VLAN 10**) and `R2` (**Sub-VLAN 20**) remain strictly separated into distinct Layer 2 broadcast domains while sharing a **single IPv4 `/24` prefix (`172.16.1.0/24`)** and a **single core SVI gateway (`Vlan100: 172.16.1.254/24`)** on `S3`.
  - Controlled inter-department communication is enabled at Layer 3 on `S3` using **Inter-Sub-VLAN Proxy ARP (`ip local-proxy-arp`)**, forcing all cross-department traffic through the core switch for policy enforcement.
- **Zero-Trust L2 Micro-Segmentation via MUX / Private VLAN (`S2`):**
  - Within the shared `172.16.200.0/24` service subnet (anchored at `S3 Vlan200: 172.16.200.33/24`), access switch `S2` enforces **Principal / Primary VLAN `200`** upstream connectivity while isolating **Group / Community VLAN `201` (`R3`)** from **Separate / Isolated VLAN `202` (`R4`)** at Layer 2.

---

## 2. Network Topology (GNS3 Production Design)

![Enterprise Campus VLAN Aggregation & PVLAN Topology](docs/topology.png)

---

## 3. Packet-Flow & Forwarding Architecture

### 3.1 Inter-Sub-VLAN Proxy ARP Resolution (`R1` in Sub-VLAN 10 ↔ `R2` in Sub-VLAN 20)

```mermaid
sequenceDiagram
    autonumber
    participant R1 as R1 (Sub-VLAN 10)<br/>172.16.1.10/24
    participant S1 as S1 (Access Switch)<br/>PVLAN Host 100/10 & 100/20
    participant S3 as S3 (Core Gateway)<br/>Vlan100: 172.16.1.254/24<br/>MAC: aabb.cc80.0100
    participant R2 as R2 (Sub-VLAN 20)<br/>172.16.1.20/24

    Note over R1,R2: Same /24 Subnet, Isolated Broadcast Domains (VLAN 10 vs VLAN 20)
    R1->>S1: Broadcast ARP Request: Who has 172.16.1.20? (Untagged -> Tagged VLAN 10)
    S1->>S3: Forward ARP Request on Trunk (VLAN 10) — NOT flooded to VLAN 20
    S3->>S1: Local Proxy ARP Reply (VLAN 100): 172.16.1.20 is at aabb.cc80.0100 (S3 Vlan100 MAC)
    S1->>R1: Deliver Proxy ARP Reply (Untagged on Et0/1)
    R1->>S3: Unicast ICMP Echo (Dst IP 172.16.1.20, Dst MAC aabb.cc80.0100)
    S3->>R2: L3 Route & Rewrite Dst MAC -> Deliver via Primary VLAN 100 -> Sub-VLAN 20
```

### 3.2 VLAN Segmentation & Forwarding Policy Matrix

| Zone | VLAN ID | Huawei Role | Cisco IOS Role | Attached Node / Port | Allowed Communication | Blocked Communication |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Campus Aggregate** | `100` | `aggregate-vlan` (Super-VLAN) | `private-vlan primary` + `Vlan100` SVI | `S3 Vlan100` (`172.16.1.254/24`) | Routes to Sub-VLANs `10`, `20` & `VLAN 200` | — |
| **Engineering** | `10` | `access-vlan 10` (Sub-VLAN) | `private-vlan community` (`100 → 10`) | `R1` (`172.16.1.10/24`) on `S1 Et0/1` | Gateway `S3`, External `200`, & `R2` *(via S3 Proxy ARP only)* | Direct L2 broadcast to `VLAN 20` |
| **Operations** | `20` | `access-vlan 20` (Sub-VLAN) | `private-vlan community` (`100 → 20`) | `R2` (`172.16.1.20/24`) on `S1 Et0/2` | Gateway `S3`, External `200`, & `R1` *(via S3 Proxy ARP only)* | Direct L2 broadcast to `VLAN 10` |
| **Service Uplink** | `200` | `mux-vlan` (Principal) | `private-vlan primary` (Promiscuous) | `S2 Et0/0` → `S1` → `S3 Vlan200` (`.33`) | Bi-directional with both `VLAN 201` & `VLAN 202` | — |
| **Partner Group** | `201` | `subordinate group` | `private-vlan community` | `R3` (`172.16.200.3/24`) on `S2 Et0/1` | Principal `VLAN 200` (`S3`, `R1`, `R2`) + same-group peers | **Blocked** from Separate `VLAN 202` (`R4`) |
| **Isolated Kiosk** | `202` | `subordinate separate` | `private-vlan isolated` | `R4` (`172.16.200.4/24`) on `S2 Et0/2` | Principal `VLAN 200` (`S3`, `R1`, `R2`) **only** | **Blocked** from `VLAN 201` (`R3`) & other `202` hosts |

---

## 4. Multi-Vendor Implementation Reference (Cisco IOS ↔ Huawei VRP)

Full production configurations are available in [`configs/cisco-ios/`](configs/cisco-ios/) and [`configs/huawei-vrp/`](configs/huawei-vrp/).

| Feature | Huawei VRP (`S-Series`) | Cisco IOS (`Catalyst / IOU L2`) |
| :--- | :--- | :--- |
| **Super-VLAN Definition** | `vlan 100`<br>` aggregate-vlan`<br>` access-vlan 10 20` | `vtp mode transparent`<br>`vlan 100`<br>` private-vlan primary`<br>` private-vlan association 10,20`<br>`interface Vlan100`<br>` private-vlan mapping 10,20` |
| **Inter-Sub-VLAN Proxy ARP** | `interface Vlanif100`<br>` arp-proxy inter-sub-vlan-proxy enable` | `interface Vlan100`<br>` ip proxy-arp`<br>` ip local-proxy-arp`<br>` no ip redirects` |
| **MUX / PVLAN Definition** | `vlan 200`<br>` mux-vlan`<br>` subordinate group 201`<br>` subordinate separate 202` | `vlan 201` → `private-vlan community`<br>`vlan 202` → `private-vlan isolated`<br>`vlan 200` → `private-vlan primary` + `private-vlan association 201,202` |
| **MUX / PVLAN Uplink** | `port default vlan 200`<br>`port mux-vlan enable` | `switchport mode private-vlan promiscuous`<br>`switchport private-vlan mapping 200 201,202` |
| **MUX / PVLAN Host Port** | `port default vlan 201`<br>`port mux-vlan enable` | `switchport mode private-vlan host`<br>`switchport private-vlan host-association 200 201` |

---

## 5. Repository Structure & Zero-Touch Automation

```text
enterprise-campus-vlan-aggregation-pvlan/
├── README.md
├── docs/
│   ├── topology.png                     # High-DPI rendered GNS3 architecture diagram
│   ├── topology.svg                     # Scalable vector topology source
│   └── verification_output.txt          # Live CLI verification capture from GNS3
├── topology/
│   └── enterprise_campus_vlan_pvlan.gns3
├── configs/
│   ├── cisco-ios/                       # Production Cisco IOS configs (S1-S3, R1-R4)
│   └── huawei-vrp/                      # Equivalent Huawei VRP configs (S1-S3, R1-R4)
└── automation/
    ├── deploy_topology.py               # Automated GNS3 REST API topology builder
    ├── push_configs.py                  # Automated Telnet device provisioning
    ├── verify_network.py                # Automated Proxy ARP & PVLAN isolation test suite
    └── requirements.txt
```

---

## 6. Production Validation & Live Verification Evidence

Full console verification logs are archived in [`docs/verification_output.txt`](docs/verification_output.txt).

### 6.1 Super-VLAN Mapping & Inter-Sub-VLAN Proxy ARP (`S3`, `R1`, `R2`)
Notice that in both `R1` and `R2`'s ARP tables, the peer host IP (`172.16.1.20` / `172.16.1.10`) resolves to **`aabb.cc80.0100`** — the exact hardware MAC address of **`S3`'s `Vlan100` SVI**, proving L2 broadcast isolation + L3 Proxy ARP mediation:
```text
S3# show vlan private-vlan
Primary Secondary Type              Ports
------- --------- ----------------- ------------------------------------------
100     10        community
100     20        community

R1# show ip arp
Protocol  Address          Age (min)  Hardware Addr   Type   Interface
Internet  172.16.1.10             -   aabb.cc00.0400  ARPA   Ethernet0/0
Internet  172.16.1.20             0   aabb.cc80.0100  ARPA   Ethernet0/0   ! <-- S3 Vlan100 Proxy MAC
Internet  172.16.1.254            0   aabb.cc80.0100  ARPA   Ethernet0/0   ! <-- S3 Vlan100 Gateway MAC

R2# ping 172.16.1.10 repeat 3 timeout 1
Sending 3, 100-byte ICMP Echos to 172.16.1.10, timeout is 1 seconds:
!!!
Success rate is 100 percent (3/3), round-trip min/avg/max = 20/39/65 ms
```

### 6.2 MUX / Private VLAN Micro-Segmentation Proof (`S2`, `R3`, `R4`)
```text
S2# show vlan private-vlan
Primary Secondary Type              Ports
------- --------- ----------------- ------------------------------------------
200     201       community         Et0/0, Et0/1
200     202       isolated          Et0/0, Et0/2

R3# ping 172.16.1.10 repeat 3 timeout 1    ! Group VLAN 201 -> Campus Sub-VLAN 10 via Principal 200: 100% (!!!)
R3# ping 172.16.200.4 repeat 3 timeout 1   ! Group VLAN 201 -> Separate VLAN 202 (R4):               0% (...) ISOLATED

R4# ping 172.16.1.10 repeat 3 timeout 1    ! Separate VLAN 202 -> Campus Sub-VLAN 10 via Principal:  100% (!!!)
R4# ping 172.16.200.3 repeat 3 timeout 1   ! Separate VLAN 202 -> Group VLAN 201 (R3):               0% (...) ISOLATED
```

---

## 7. Key Engineering Takeaways

1. **Asymmetric PVLAN Tagging Across 802.1Q Trunks (`S1 ↔ S3`):** On Cisco IOS switches emulating Super-VLAN aggregation via Private VLANs + `private-vlan mapping`, upstream frames from `R1`/`R2` traverse the `S1 ↔ S3` trunk tagged with **Secondary VLANs `10` and `20`**, whereas downstream routed replies from `S3`'s `interface Vlan100` traverse the trunk tagged with **Primary VLAN `100`**. Both switches must therefore run `vtp mode transparent`, share identical PVLAN associations, and explicitly permit `10,20,100` on the interconnecting trunk.
2. **Suppressing ICMP Redirects (`no ip redirects`):** When `ip local-proxy-arp` mediates traffic between two hosts inside the same `/24` subnet (`172.16.1.10` and `172.16.1.20`), `no ip redirects` should be configured on the SVI so the gateway never instructs endpoints to bypass the Layer 3 hop.
