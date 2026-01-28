import shutil
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APPS_DIR = os.path.join(BASE_DIR, 'apps')

print(f"Base Dir: {BASE_DIR}")
print(f"Apps Dir: {APPS_DIR}")

if not os.path.exists(APPS_DIR):
    os.makedirs(APPS_DIR)
    print("Created apps dir")

for app in ['core', 'events']:
    src = os.path.join(BASE_DIR, app)
    dst = os.path.join(APPS_DIR, app)
    
    print(f"Checking {src}...")
    if os.path.exists(src):
        print(f"Moving {src} to {dst}...")
        if os.path.exists(dst):
            print(f"Destination {dst} already exists. Skipping.")
        else:
            try:
                shutil.move(src, dst)
                print(f"Successfully moved {app}")
            except Exception as e:
                print(f"FAILED to move {app}: {e}")
    else:
        print(f"Source {src} does not exist. (Already moved?)")

print("Files in apps:")
print(os.listdir(APPS_DIR))
