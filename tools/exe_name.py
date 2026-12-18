import json, sys
print(json.load(open(f"characters/{sys.argv[1]}/character.json", encoding="utf-8"))["exe"])
