import shutil
import os

os.makedirs('apps', exist_ok=True)

for app in ['core', 'events']:
    if os.path.exists(app):
        print(f"Moving {app} to apps/{app}...")
        try:
            shutil.move(app, os.path.join('apps', app))
            print("Success.")
        except Exception as e:
            print(f"Error moving {app}: {e}")
    else:
        print(f"{app} not found in root (already moved?)")

if os.path.exists('manage.py'):
    print("manage.py exists.")
