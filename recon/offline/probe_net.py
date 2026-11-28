import socket

lines = []
try:
    with socket.create_connection(("1.1.1.1", 443), timeout=5):
        lines.append("1.1.1.1:443 -> OK")
except Exception as e:
    lines.append(f"1.1.1.1:443 -> {type(e).__name__}: {e}")

try:
    res = socket.getaddrinfo("pypi.org", 443)
    lines.append(f"pypi.org:443 -> OK ({len(res)} addr)")
except Exception as e:
    lines.append(f"pypi.org:443 -> {type(e).__name__}: {e}")

print("\n".join(lines))
