"""Exact IPv4/IPv6 edge-case matrix for fetch._is_public. Pure function; no sockets."""
import ipaddress
import sys

sys.path.insert(0, '/tmp/ai04e/pr38')
import django  # noqa: E402
import os  # noqa: E402

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.synthetic_test_settings')
os.environ.setdefault('DAROOBANK_DEBUG', '1')
django.setup()
from sources.intelligence import fetch  # noqa: E402

# (address, expected_public, note)
CASES = [
    # IPv4
    ('8.8.8.8', True, 'public unicast'),
    ('1.1.1.1', True, 'public unicast'),
    ('0.0.0.0', False, 'this-network'),
    ('10.0.0.1', False, 'RFC1918'),
    ('172.16.0.1', False, 'RFC1918'),
    ('172.31.255.255', False, 'RFC1918 top'),
    ('192.168.1.1', False, 'RFC1918'),
    ('100.64.0.1', False, 'CGNAT 100.64/10'),
    ('127.0.0.1', False, 'loopback'),
    ('169.254.169.254', False, 'link-local / cloud metadata'),
    ('192.0.0.1', False, 'IETF protocol assignments'),
    ('192.0.2.1', False, 'TEST-NET-1'),
    ('198.18.0.1', False, 'benchmarking 198.18/15'),
    ('198.51.100.1', False, 'TEST-NET-2'),
    ('203.0.113.1', False, 'TEST-NET-3'),
    ('224.0.0.1', False, 'multicast'),
    ('239.255.255.255', False, 'multicast top'),
    ('240.0.0.1', False, 'reserved 240/4'),
    ('255.255.255.255', False, 'broadcast'),
    # IPv6 natives
    ('2606:4700:4700::1111', True, 'public IPv6 unicast'),
    ('2001:4860:4860::8888', True, 'public IPv6 unicast'),
    ('::', False, 'unspecified'),
    ('::1', False, 'loopback'),
    ('fe80::1', False, 'link-local'),
    ('fc00::1', False, 'ULA'),
    ('fd12:3456::1', False, 'ULA'),
    ('ff02::1', False, 'multicast link-local'),
    ('ff0e::1', False, 'multicast global scope'),
    ('fec0::1', False, 'deprecated site-local'),
    ('2001:db8::1', False, 'documentation'),
    ('3fff::1', False, 'v3: documentation RFC9637'),
    ('5f00::1', False, 'v3: SRv6 SID space'),
    ('2001:20::1', False, 'v3: ORCHIDv2'),
    # embedded IPv4
    ('::ffff:127.0.0.1', False, 'mapped loopback'),
    ('::ffff:10.1.2.3', False, 'mapped RFC1918'),
    ('::ffff:8.8.8.8', True, 'mapped public'),
    ('::ffff:169.254.169.254', False, 'mapped metadata'),
    ('64:ff9b::7f00:1', False, 'NAT64 WKP to loopback'),
    ('64:ff9b::a00:1', False, 'NAT64 WKP to RFC1918'),
    ('64:ff9b::808:808', True, 'NAT64 WKP to public'),
    ('64:ff9b:1::a00:1', None, 'NAT64 local-use 64:ff9b:1::/48 (RFC8215): probe only'),
    ('::7f00:1', False, 'IPv4-compatible loopback'),
    ('::a00:1', False, 'IPv4-compatible RFC1918'),
    ('::ffff:0:10.0.0.1', False, 'SIIT translated RFC1918'),
    ('::ffff:0:8.8.8.8', True, 'SIIT translated public'),
    ('2002:7f00:1::', False, '6to4 embedding loopback'),
    ('2002:808:808::', True, '6to4 embedding public'),
    ('2001:0:4136:e378:8000:63bf:3fff:fdd2', None, 'Teredo: probe only'),
]

rows = []
mismatch = []
for literal, expected, note in CASES:
    addr = ipaddress.ip_address(literal)
    got = fetch._is_public(addr)
    status = 'n/a' if expected is None else ('OK' if got == expected else 'MISMATCH')
    rows.append((literal, expected, got, status, note))
    if status == 'MISMATCH':
        mismatch.append(literal)

for r in rows:
    print(f'{r[3]:8} expected={str(r[1]):5} got={str(r[2]):5} {r[0]:<42} {r[4]}')
print('TOTAL', len(rows), 'MISMATCH', len(mismatch), mismatch)
