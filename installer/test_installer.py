#!/usr/bin/env python3
"""Checks for the CraftRank installers. Runs on Linux, needs no WoW and no network.

    python3 installer/test_installer.py            (also: python3 -m unittest installer/test_installer.py -v)

Both installers are run against a fake "World of Warcraft" tree in a temp folder, in their
non-interactive mode (--yes / -Yes with --wow-dir / -WowDir). The PowerShell script needs
`pwsh` (preinstalled on GitHub's ubuntu runners); without it those tests are skipped.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SH = HERE / "Install CraftRank (Mac).command"
PS1 = HERE / "Install-CraftRank.ps1"
BAT = HERE / "Install CraftRank (Windows).bat"
PWSH = shutil.which("pwsh")
IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


def make_source(base: Path, version: str) -> Path:
    src = base / f"src-{version}" / "CraftRank"
    (src / "Data").mkdir(parents=True)
    (src / "CraftRank.toc").write_text(f"## Interface: 16001\n## Title: CraftRank\n## Version: {version}\n")
    (src / "Core.lua").write_text(f"-- {version}\n")
    (src / "Data" / "Vendors.lua").write_text("-- data\n")
    return src


def make_wow(base: Path, clients=("_forever_", "_retail_", "_classic_era_"), name="World of Warcraft") -> Path:
    """A fake WoW folder: _forever_ has WTF only, _retail_ has Interface/AddOns, _classic_era_ a Wow.exe."""
    root = base / name
    root.mkdir(parents=True)
    for c in clients:
        d = root / c
        d.mkdir()
        if c == "_forever_":
            (d / "WTF" / "Account").mkdir(parents=True)
            (d / "WTF" / "Account" / "keep.txt").write_text("my settings")
        elif c == "_retail_":
            (d / "Interface" / "AddOns").mkdir(parents=True)
        else:
            (d / "WowClassic.exe").write_text("")
    (root / "Data").mkdir()  # not a client
    return root


class Runner:
    """Runs one installer; subclasses build the command line."""

    def run(self, root, src, extra=(), stdin=None, env=None):
        raise NotImplementedError


class ShRunner(Runner):
    def run(self, root, src, extra=(), stdin=None, env=None):
        cmd = ["bash", str(SH), "--source", str(src)]
        if root is not None:
            cmd += ["--wow-dir", str(root)]
        cmd += list(extra)
        return subprocess.run(cmd, input=stdin, capture_output=True, text=True, env=env or clean_env())


class PsRunner(Runner):
    def run(self, root, src, extra=(), stdin=None, env=None):
        cmd = [PWSH, "-NoProfile", "-File", str(PS1), "-Source", str(src)]
        if root is not None:
            cmd += ["-WowDir", str(root)]
        for e in extra:  # translate the shared option names
            cmd.append({"--yes": "-Yes", "--no-pause": "-NoPause"}.get(e, e))
        return subprocess.run(cmd, input=stdin, capture_output=True, text=True, env=env or clean_env())


def clean_env():
    env = dict(os.environ)
    for k in ("CRAFTRANK_WOW_DIR", "CRAFTRANK_CLIENT", "CRAFTRANK_SOURCE"):
        env.pop(k, None)
    return env


class InstallerCases:
    """Shared scenarios. A subclass sets `runner` and `client_opt` (the flag naming a client)."""

    runner: Runner
    client_opt = "--client"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="crtest-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src1 = make_source(self.tmp, "1.0.0")
        self.src2 = make_source(self.tmp, "2.0.0")

    def test_install_picks_forever_and_leaves_wtf_alone(self):
        root = make_wow(self.tmp)
        r = self.runner.run(root, self.src1, ["--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        toc = root / "_forever_" / "Interface" / "AddOns" / "CraftRank" / "CraftRank.toc"
        self.assertTrue(toc.is_file(), "AddOns was not created or addon not copied")
        self.assertIn("1.0.0", r.stdout)
        self.assertIn("/reload", r.stdout)
        self.assertEqual((root / "_forever_" / "WTF" / "Account" / "keep.txt").read_text(), "my settings")
        self.assertFalse((root / "_retail_" / "Interface" / "AddOns" / "CraftRank").exists())
        self.assertFalse((root / "_forever_" / "Interface" / "AddOns" / "CraftRank.new").exists())
        self.assertFalse((root / "_forever_" / "Interface" / "AddOns" / "CraftRank.bak").exists())

    def test_update_keeps_one_backup(self):
        root = make_wow(self.tmp)
        addons = root / "_forever_" / "Interface" / "AddOns"
        self.assertEqual(self.runner.run(root, self.src1, ["--yes"]).returncode, 0)
        (addons / "CraftRank" / "extra.txt").write_text("x")
        r = self.runner.run(root, self.src2, ["--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2.0.0", r.stdout)
        self.assertIn("CraftRank.bak", r.stdout)
        self.assertIn("1.0.0", r.stdout)
        self.assertIn("2.0.0", (addons / "CraftRank" / "CraftRank.toc").read_text())
        self.assertFalse((addons / "CraftRank" / "extra.txt").exists())
        self.assertIn("1.0.0", (addons / "CraftRank.bak" / "CraftRank.toc").read_text())
        # a third install replaces the backup, no CraftRank.bak.bak or nesting
        self.assertEqual(self.runner.run(root, self.src1, ["--yes"]).returncode, 0)
        self.assertIn("2.0.0", (addons / "CraftRank.bak" / "CraftRank.toc").read_text())
        self.assertEqual(sorted(p.name for p in addons.iterdir()), ["CraftRank", "CraftRank.bak"])

    def test_several_clients_without_forever_needs_a_choice(self):
        root = make_wow(self.tmp, clients=("_retail_", "_classic_era_"))
        r = self.runner.run(root, self.src1, ["--yes"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertFalse((root / "_retail_" / "Interface" / "AddOns" / "CraftRank").exists())
        r = self.runner.run(root, self.src1, ["--yes", self.client_opt, "_classic_era_"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((root / "_classic_era_" / "Interface" / "AddOns" / "CraftRank" / "CraftRank.toc").is_file())

    def test_interactive_pick_by_number(self):
        root = make_wow(self.tmp, clients=("_retail_", "_classic_era_"))
        r = self.runner.run(root, self.src1, ["--no-pause"], stdin="2\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Several WoW clients", r.stdout)
        self.assertIn("[1]", r.stdout)
        self.assertIn("[2]", r.stdout)
        # clients are listed in folder order; number 2 is the second one listed
        listed = [ln for ln in r.stdout.splitlines() if ln.strip().startswith("[")]
        chosen = "_classic_era_" if "_classic_era_" in listed[1] else "_retail_"
        self.assertTrue((root / chosen / "Interface" / "AddOns" / "CraftRank").is_dir())

    def test_interactive_enter_takes_forever_default(self):
        root = make_wow(self.tmp)
        r = self.runner.run(root, self.src1, ["--no-pause"], stdin="\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((root / "_forever_" / "Interface" / "AddOns" / "CraftRank").is_dir())

    def test_a_client_folder_given_directly(self):
        root = make_wow(self.tmp)
        r = self.runner.run(root / "_retail_", self.src1, ["--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((root / "_retail_" / "Interface" / "AddOns" / "CraftRank").is_dir())
        # ... and the AddOns folder pasted by mistake
        r = self.runner.run(root / "_retail_" / "Interface" / "AddOns", self.src2, ["--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2.0.0", (root / "_retail_" / "Interface" / "AddOns" / "CraftRank" / "CraftRank.toc").read_text())

    def test_path_not_found(self):
        r = self.runner.run(self.tmp / "nope", self.src1, ["--yes"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not found", (r.stdout + r.stderr).lower())

    def test_folder_without_a_client(self):
        empty = self.tmp / "empty"
        (empty / "Data").mkdir(parents=True)
        r = self.runner.run(empty, self.src1, ["--yes"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_missing_source(self):
        root = make_wow(self.tmp)
        r = self.runner.run(root, self.tmp / "no-such-source", ["--yes"])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Extract" if "ps" in type(self).__name__.lower() else "Unzip", r.stdout + r.stderr)

    def test_no_wow_found_non_interactive(self):
        """No folder given: only the default locations are searched (none exist here)."""
        env = clean_env()
        env["HOME"] = str(self.tmp)  # nothing under ~/Applications either
        r = self.runner.run(None, self.src1, ["--yes"], env=env)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not found", (r.stdout + r.stderr).lower())

    @unittest.skipIf(IS_ROOT, "root ignores file permissions")
    def test_permission_denied_is_explained_and_old_version_survives(self):
        root = make_wow(self.tmp)
        addons = root / "_forever_" / "Interface" / "AddOns"
        self.assertEqual(self.runner.run(root, self.src1, ["--yes"]).returncode, 0)
        addons.chmod(stat.S_IRUSR | stat.S_IXUSR)
        try:
            r = self.runner.run(root, self.src2, ["--yes"])
        finally:
            addons.chmod(stat.S_IRWXU)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("1.0.0", (addons / "CraftRank" / "CraftRank.toc").read_text())
        self.assertIn("ermission", r.stdout + r.stderr)


class ShTests(InstallerCases, unittest.TestCase):
    runner = ShRunner()

    def test_shellcheck(self):
        sc = shutil.which("shellcheck")
        if not sc:
            self.skipTest("shellcheck not installed")
        r = subprocess.run([sc, str(SH)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_script_is_bash_3_2_friendly_text(self):
        raw = SH.read_bytes()
        self.assertTrue(raw.startswith(b"#!/bin/bash\n"))
        self.assertNotIn(b"\r", raw, "CRLF would break the shebang on macOS")
        code = b"\n".join(ln for ln in raw.splitlines() if not ln.lstrip().startswith(b"#"))
        for bad in (b"declare -A", b"mapfile", b"readarray", b",,}", b"^^}"):
            self.assertNotIn(bad, code)

    def test_dragged_path_with_escapes_and_quotes(self):
        root = make_wow(self.tmp, name="My Games")
        for arg in (str(root).replace(" ", "\\ ") + " ", "'" + str(root) + "'", '"' + str(root) + '/"'):
            r = self.runner.run(arg, self.src1, ["--yes"])
            self.assertEqual(r.returncode, 0, arg + "\n" + r.stdout + r.stderr)

    def test_interactive_drag_in_when_nothing_found(self):
        root = make_wow(self.tmp, clients=("_forever_",))
        env = clean_env()
        env["HOME"] = str(self.tmp)
        r = subprocess.run(["bash", str(SH), "--source", str(self.src1), "--no-pause"],
                           input=str(root) + "\n", capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("not found in the usual places", r.stdout)
        self.assertTrue((root / "_forever_" / "Interface" / "AddOns" / "CraftRank").is_dir())

    def test_env_var_is_used(self):
        root = make_wow(self.tmp)
        env = clean_env()
        env["CRAFTRANK_WOW_DIR"] = str(root)
        r = subprocess.run(["bash", str(SH), "--source", str(self.src1), "--yes"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_unknown_option(self):
        r = subprocess.run(["bash", str(SH), "--bogus"], capture_output=True, text=True, env=clean_env())
        self.assertEqual(r.returncode, 1)


@unittest.skipUnless(PWSH, "pwsh not installed")
class PsTests(InstallerCases, unittest.TestCase):
    runner = PsRunner() if PWSH else None
    client_opt = "-Client"

    def test_script_parses_and_is_plain_ascii_crlf(self):
        data = PS1.read_bytes()
        data.decode("ascii")  # Windows PowerShell 5.1 reads BOM-less files as ANSI: keep it ASCII
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""), "use CRLF line endings")
        r = subprocess.run([PWSH, "-NoProfile", "-Command",
                            "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
                            f"'{PS1}',[ref]$t,[ref]$e); if($e){{$e|Out-String; exit 1}}"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_powershell_7_only_syntax(self):
        text = PS1.read_text()
        for bad in ("??", "?.", "&&", "||", "ForEach-Object -Parallel", "$IsWindows", "$IsMacOS"):
            code = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
            self.assertNotIn(bad, code, f"{bad} does not exist in Windows PowerShell 5.1")

    def test_script_analyzer_if_available(self):
        r = subprocess.run([PWSH, "-NoProfile", "-Command",
                            "if (-not (Get-Module -ListAvailable PSScriptAnalyzer)) { exit 77 }; "
                            f"$r = Invoke-ScriptAnalyzer -Path '{PS1}' -Severity Error,Warning "
                            "-ExcludeRule PSAvoidUsingWriteHost,PSUseShouldProcessForStateChangingFunctions,PSAvoidUsingPositionalParameters; "
                            "if ($r) { $r | Format-List | Out-String; exit 1 }"],
                           capture_output=True, text=True)
        if r.returncode == 77:
            self.skipTest("PSScriptAnalyzer not installed")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class BuiltZipTests(unittest.TestCase):
    """Build the real beta zip, extract it like a user would, and run the installer that is inside."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(HERE.parent / "tools"))
        import build_release
        cls.tmp = Path(tempfile.mkdtemp(prefix="crzip-"))
        cls.plain, cls.beta = build_release.build(cls.tmp / "dist")
        cls.version = build_release.toc_version()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, True)

    def extract(self, name):
        dest = Path(tempfile.mkdtemp(prefix="crx-", dir=self.tmp))
        if shutil.which("unzip"):  # like a real extractor: honours the mode bits
            subprocess.run(["unzip", "-q", str(self.beta), "-d", str(dest)], check=True)
        else:
            import zipfile
            zipfile.ZipFile(self.beta).extractall(dest)
        return dest

    def test_names(self):
        self.assertEqual(self.beta.name, f"CraftRank-{self.version}-beta.zip")
        self.assertEqual(self.plain.name, f"CraftRank-{self.version}.zip")

    def test_mac_installer_from_the_zip(self):
        d = self.extract("mac")
        cmd = d / "Install CraftRank (Mac).command"
        if shutil.which("unzip"):
            self.assertTrue(os.access(cmd, os.X_OK), ".command lost its executable bit")
        root = make_wow(d)
        r = subprocess.run([str(cmd), "--wow-dir", str(root), "--yes"], capture_output=True, text=True, env=clean_env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"Installed CraftRank {self.version}", r.stdout)
        self.assertTrue((root / "_forever_" / "Interface" / "AddOns" / "CraftRank" / "Core.lua").is_file())
        self.assertTrue((root / "_forever_" / "Interface" / "AddOns" / "CraftRank" / "Data" / "Vendors.lua").is_file())

    @unittest.skipUnless(PWSH, "pwsh not installed")
    def test_windows_installer_from_the_zip(self):
        d = self.extract("win")
        root = make_wow(d)
        r = subprocess.run([PWSH, "-NoProfile", "-File", str(d / "Install-CraftRank.ps1"), "-WowDir", str(root), "-Yes"],
                           capture_output=True, text=True, env=clean_env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"Installed CraftRank {self.version}", r.stdout)
        self.assertTrue((root / "_forever_" / "Interface" / "AddOns" / "CraftRank" / "CraftRank.toc").is_file())

    def test_zero_surprises_in_the_addon_zip(self):
        import zipfile
        names = zipfile.ZipFile(self.plain).namelist()
        self.assertTrue(all(n.startswith("CraftRank/") for n in names))
        self.assertIn("CraftRank/CraftRank.toc", names)


class FileTests(unittest.TestCase):
    def test_bat_is_crlf_and_calls_the_ps1(self):
        data = BAT.read_bytes()
        data.decode("ascii")
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertIn(b"-ExecutionPolicy Bypass", data)
        self.assertIn(b"-NoProfile", data)
        self.assertIn(b"Install-CraftRank.ps1", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
