import sys
import binascii

path = sys.argv[1]
print("[+] Loading:", path)

data = open(path, "rb").read()

print("\n[+] Total size:", len(data), "bytes")

print("\n--- HEX FULL (first 500 bytes) ---")
print(binascii.hexlify(data[:500]).decode())

print("\n--- BYTE STATS ---")
from collections import Counter
freq = Counter(data)
for b, count in freq.most_common(20):
    print(f"0x{b:02x} : {count}")

print("\n--- ENTROPY CHECK ---")
import math
entropy = -sum((c/len(data)) * math.log2(c/len(data)) for c in freq.values())
print("Entropy:", entropy)

  