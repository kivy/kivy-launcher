import os
import sys
import traceback
from configparser import ConfigParser
from subprocess import Popen

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.properties import ListProperty, ObjectProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.utils import platform

KIVYLAUNCHER_PATHS = os.environ.get("KIVYLAUNCHER_PATHS")


class ProjectItem(BoxLayout):
    title = StringProperty()
    author = StringProperty()
    orientation = StringProperty()
    entrypoint = StringProperty()
    logo = StringProperty()
    launcher = ObjectProperty()


class Launcher(App):
    paths = ListProperty()

    def log(self, msg):
        print(f"[KivyLauncher] {msg}")

    def build(self):
        self.log('start of log')
        if KIVYLAUNCHER_PATHS:
            self.paths.extend(KIVYLAUNCHER_PATHS.split(","))

        if platform == 'android':
            from android.permissions import Permission, request_permissions
            from jnius import autoclass

            request_permissions([
                Permission.READ_EXTERNAL_STORAGE,
                Permission.WRITE_EXTERNAL_STORAGE,
            ])

            VERSION = autoclass('android.os.Build$VERSION')
            Environment = autoclass('android.os.Environment')

            # Android 11+ (API 30+): open "All files access" toggle if not yet granted
            if VERSION.SDK_INT >= 30 and not Environment.isExternalStorageManager():
                Intent = autoclass('android.content.Intent')
                Settings = autoclass('android.provider.Settings')
                Uri = autoclass('android.net.Uri')
                PythonActivity = autoclass('org.kivy.android.PythonActivity')

                intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
                intent.setData(
                    Uri.parse("package:" + PythonActivity.mActivity.getPackageName())
                )
                PythonActivity.mActivity.startActivity(intent)

            sdcard_path = Environment.getExternalStorageDirectory().getAbsolutePath()
            self.paths = [os.path.join(sdcard_path, "kivy")]
        else:
            self.paths = [os.path.expanduser("~/kivy")]

        self.root = Builder.load_file("launcher/app.kv")
        self.safe_refresh_entries()
        return self.root
    def on_pause(self):
        # Keep Kivy alive while the Android Settings permission screen is open
        return True
        
    def on_resume(self):
        # Automatically rescan /sdcard/kivy after returning from Android Settings
        Clock.schedule_once(lambda dt: self.safe_refresh_entries(), 0.2)
        return True

    def safe_refresh_entries(self):
        try:
            self.refresh_entries()
        except Exception as e:
            self.log(f'Error scanning entries: {e}')
            traceback.print_exc()

    def refresh_entries(self):
        container = self.root.ids.container
        container.clear_widgets()
        entries = []

        for path in self.paths:
            if not os.path.isdir(path):
                try:
                    os.makedirs(path, exist_ok=True)
                except Exception:
                    continue

            try:
                subfolders = sorted(os.listdir(path))
            except PermissionError:
                self.log(f'Permission denied reading: {path}')
                continue

            for folder in subfolders:
                project_dir = os.path.join(path, folder)
                if not os.path.isdir(project_dir):
                    continue

                android_txt = os.path.join(project_dir, "android.txt")
                main_py = os.path.join(project_dir, "main.py")
                if not (os.path.isfile(android_txt) and os.path.isfile(main_py)):
                    continue

                entry = self.read_android_txt(android_txt, project_dir, main_py)
                if entry:
                    entries.append(entry)

        if not entries:
            self.root.ids.empty_label.opacity = 1
            self.root.ids.empty_label.text = (
                "Please install application in one of the following directories:\n\n"
                + "\n".join(self.paths)
            )
        else:
            self.root.ids.empty_label.opacity = 0
            for entry in entries:
                item = ProjectItem(
                    title=entry["title"],
                    author=entry["author"],
                    orientation=entry["orientation"],
                    entrypoint=entry["entrypoint"],
                    logo=entry["logo"],
                    launcher=self,
                )
                container.add_widget(item)

    def read_android_txt(self, android_txt, project_dir, main_py):
        parser = ConfigParser()
        try:
            with open(android_txt, "r", encoding="utf-8") as f:
                content = f.read()
            parser.read_string("[app]\n" + content)
        except Exception as e:
            self.log(f"Failed parsing {android_txt}: {e}")
            return None

        if not parser.has_section("app"):
            return None

        logo_path = os.path.join(project_dir, "icon.png")
        if not os.path.isfile(logo_path):
            logo_path = "data/logo/kivy-icon-64.png"

        return {
            "title": parser.get("app", "title", fallback=os.path.basename(project_dir)),
            "author": parser.get("app", "author", fallback="Unknown"),
            "orientation": parser.get("app", "orientation", fallback="portrait"),
            "entrypoint": main_py,
            "logo": logo_path,
        }
"""
    def start_activity(self, entrypoint, orientation="portrait"):
        if platform == "android":
            self.start_android_activity(entrypoint, orientation)
        else:
            self.start_desktop_activity(entrypoint)

    def start_android_activity(self, entrypoint, orientation):
        from jnius import autoclass, cast

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        String = autoclass("java.lang.String")

        activity = PythonActivity.mActivity
        intent = Intent(activity.getApplicationContext(), PythonActivity)
        intent.putExtra(String("entrypoint"), String(entrypoint))
        intent.putExtra(String("orientation"), String(orientation))
        activity.startActivity(intent)

    def start_desktop_activity(self, entrypoint):
        env = os.environ.copy()
        env["KIVYLAUNCHER_ENTRYPOINT"] = entrypoint
        Popen([sys.executable, entrypoint], cwd=os.path.dirname(entrypoint), env=env)
"""
    selected_entrypoint = None

    def start_activity(self, entrypoint, orientation="portrait"):
        if platform == "android":
            self.start_android_activity(entrypoint, orientation)
        else:
            self.start_desktop_activity(entrypoint)

    def start_android_activity(self, entrypoint, orientation):
        Launcher.selected_entrypoint = entrypoint
        self.stop()

    def start_desktop_activity(self, entrypoint):
        env = os.environ.copy()
        env["KIVYLAUNCHER_ENTRYPOINT"] = entrypoint
        Popen([sys.executable, entrypoint], cwd=os.path.dirname(entrypoint), env=env)
        
