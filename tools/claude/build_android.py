#!/usr/bin/env python3
"""Builds the Android apps on this computer, to try a workflow change before a release.

    python3 tools/claude/build_android.py [embiggen|scapetext] [--sdk FOLDER] [--out FOLDER]

Runs the steps straight out of .github/workflows/build-apk.yml, so it can't drift
from the real build. The files aren't signed, so they can't be installed: use them
to see that the build works and what's inside. Downloads the Android SDK (about
700 MB) to --sdk the first time. Needs Java 21, Node 22, rsync, jq and PyYAML.
"""
import argparse
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SDK_TOOLS = 'https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip'
SDK_PACKAGES = ['platform-tools', 'platforms;android-36', 'build-tools;36.0.0', 'build-tools;35.0.0']


def install_sdk(sdk):
    """Downloads the Android SDK into a folder, unless it's already there."""
    manager = sdk / 'cmdline-tools/latest/bin/sdkmanager'
    if not manager.exists():
        sdk.mkdir(parents=True, exist_ok=True)
        archive, _ = urllib.request.urlretrieve(SDK_TOOLS)
        with zipfile.ZipFile(archive) as tools:
            tools.extractall(sdk / 'cmdline-tools')
        (sdk / 'cmdline-tools/cmdline-tools').rename(sdk / 'cmdline-tools/latest')
        for tool in manager.parent.iterdir():
            tool.chmod(0o755)
    if not all((sdk / package.replace(';', '/')).exists() for package in SDK_PACKAGES):
        quiet = {'stdout': subprocess.DEVNULL, 'check': True}
        subprocess.run([manager, f'--sdk_root={sdk}', '--licenses'], input=b'y\n' * 50, **quiet)
        subprocess.run([manager, f'--sdk_root={sdk}', *SDK_PACKAGES], **quiet)


def run_steps(job, app, work, sdk):
    """Runs one app's build steps from the workflow in a copy of the repo, leaving out the signing."""
    values = next(entry for entry in job['strategy']['matrix']['include'] if entry['app'] == app)
    env = {**os.environ, 'ANDROID_HOME': str(sdk), 'PIP_BREAK_SYSTEM_PACKAGES': '1', 'PIP_ROOT_USER_ACTION': 'ignore',
           # These two stay outside the repo's copy, or they'd end up inside the app.
           'GITHUB_ENV': str(work.parent / 'github-env'), 'RUNNER_TEMP': str(work.parent), 'GITHUB_WORKSPACE': str(work)}
    for step in job['steps']:
        only = step.get('if')    # the workflow only uses: matrix.app == '<app>'
        if 'run' not in step or step['name'] == 'Sign' or (only and only != f"matrix.app == '{app}'"):
            continue
        script = step['run']
        for name, value in values.items():
            script = script.replace('${{ matrix.%s }}' % name, value)
        print(f"{app}: {step['name']}", flush=True)
        subprocess.run(['bash', '-e', '-c', script], cwd=work / step.get('working-directory', '.'), env=env, check=True)
        if Path(env['GITHUB_ENV']).exists():    # variables a step set for the ones after it
            env.update(line.split('=', 1) for line in Path(env['GITHUB_ENV']).read_text().splitlines())


def main():
    """Builds the chosen app, or both."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('app', nargs='?', choices=['embiggen', 'scapetext'])
    parser.add_argument('--sdk', type=Path, default=Path.home() / 'android-sdk')
    parser.add_argument('--out', type=Path, default=Path(tempfile.gettempdir()) / 'embiggen-apk')
    options = parser.parse_args()
    install_sdk(options.sdk.resolve())
    options.out.mkdir(parents=True, exist_ok=True)
    job = yaml.safe_load((ROOT / '.github/workflows/build-apk.yml').read_text())['jobs']['build']
    for app in [options.app] if options.app else ['embiggen', 'scapetext']:
        with tempfile.TemporaryDirectory(prefix=f'{app}-build-') as folder:
            work = Path(folder) / 'repo'
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns('.git'))
            run_steps(job, app, work, options.sdk.resolve())
            outputs = work / 'cap-build/android/app/build/outputs'
            shutil.copy(outputs / 'apk/release/app-release-unsigned.apk', options.out / f'{app}-unsigned.apk')
            shutil.copy(outputs / 'bundle/release/app-release.aab', options.out / f'{app}-unsigned.aab')
        print(f'{app}: done, in {options.out}', flush=True)


if __name__ == '__main__':
    main()
