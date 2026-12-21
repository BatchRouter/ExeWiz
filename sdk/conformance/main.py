import sys
import exewiz_sdk as sdk

if sdk.save_path("tally").name != "slot-tally.txt":
    sys.exit(2)
try:
    sdk.save_path("../escape")
    sys.exit(2)
except ValueError:
    pass

count = int(sys.argv[1])
actions = {"add": min(count + 1, 999), "undo": max(count - 1, 0), "reset": 0}
if sys.argv[2] not in actions:
    sys.exit(2)
print(actions[sys.argv[2]])
