import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a4s_mock import crc
F = """*00SR=HD!|*D031=0006397834,0000001119,1750,030,005FC!|*C=1005LK!|*T00:11:06=1751,0,1,00,00,01066,000,0,0JH!|*D031=0006397835,0000001119,1750,030,005FB!|*T00:11:07=1751,0,1,00,00,01066,000,0,0JG!|*T07:11:30=1697,0,1,00,00,170,000FM!|*D511A=0010564936,0000001399DI!|*Y01PL!|*N010G!|*X00PN!"""
print("manual rule / without * and !")
for f in F.split("|"): print("ok " if crc(f[:-3]) == f[-3:-1] else "   ", "ok " if crc(f[:-3], True) == f[-3:-1] else "   ", f)
