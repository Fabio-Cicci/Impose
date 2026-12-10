"""Compila l'app desktop con PyInstaller e crea il file da distribuire, con la versione nel nome:
  macOS    -> <App>-<versione>-Intel.dmg | <App>-<versione>-AppleSilicon.dmg   (app firmata ad hoc)
  Windows  -> <App>-<versione>-windows.zip
PyInstaller non fa cross-compile: eseguire su macOS per macOS, su Windows per Windows.
La versione è nel file VERSION; la build è il numero dei commit (scritta in app/_build.py)."""
import plistlib
import platform
import shutil
import subprocess
import sys
from pathlib import Path

APP = "Impose"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import version as ver  # noqa: E402

VERSION = ver.version()
BUILD = ver.build()
(ROOT / "app" / "_build.py").write_text(f"BUILD = {BUILD}\n")

sep = ";" if sys.platform == "win32" else ":"  # separatore di --add-data per sistema
cmd = [
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", APP,
    "--add-data", f"VERSION{sep}.",
    "--add-data", f"static{sep}static",
    "--add-data", f"fonts-ofl{sep}fonts-ofl",
    "--add-data", f"db/schema_sqlite.sql{sep}db",
    "--add-data", f"app/license_pubkey.b64{sep}app",
    "--collect-all", "webview",
    # ReportLab carica i moduli dei codici a barre per nome (exec) e usa i propri font: PyInstaller non li vede
    "--collect-all", "reportlab",
    # il desktop usa solo SQLite: libpq non serve e alzerebbe la versione minima di macOS
    "--hidden-import", "uvicorn.loops.auto", "--hidden-import", "uvicorn.protocols.http.auto",
    "--hidden-import", "app._build",
]
# icona dell'app (rigenerabile con packaging/make_icons.py dall'immagine sorgente)
cmd += ["--icon", str(ROOT / "packaging" / "icons" / ("Impose.ico" if sys.platform == "win32" else "Impose.icns"))]
if sys.platform == "win32":  # versione nelle proprietà del file .exe (4 numeri: versione.build)
    a, b, c = (int(x) for x in VERSION.split("."))
    vi = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({a}, {b}, {c}, {BUILD}), prodvers=({a}, {b}, {c}, {BUILD}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', ''), StringStruct('FileDescription', '{APP}'),
    StringStruct('FileVersion', '{VERSION}.{BUILD}'), StringStruct('InternalName', '{APP}'),
    StringStruct('ProductName', '{APP}'), StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "version_info.txt").write_text(vi)
    cmd += ["--version-file", str(ROOT / "build" / "version_info.txt")]
subprocess.run([*cmd, "packaging/entry.py"], check=True, cwd=ROOT)

dist = ROOT / "dist"
if sys.platform == "darwin":
    app = dist / f"{APP}.app"
    plist = app / "Contents" / "Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(CFBundleShortVersionString=VERSION, CFBundleVersion=str(BUILD))  # leggibile / crescente
    plist.write_bytes(plistlib.dumps(info))
    # firma ad hoc coerente di tutto il pacchetto (dopo la modifica del plist): senza, macOS può dichiarare l'app "danneggiata"
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
    arch = "AppleSilicon" if platform.machine() == "arm64" else "Intel"
    out = ROOT / f"{APP}-{VERSION}-{arch}.dmg"
    stage = ROOT / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    subprocess.run(["cp", "-R", str(app), str(stage)], check=True)
    (stage / "Applicazioni").symlink_to("/Applications")
    subprocess.run(["hdiutil", "create", "-volname", f"{APP} {VERSION}", "-srcfolder", str(stage),
                    "-format", "UDZO", "-ov", str(out)], check=True)
    shutil.rmtree(stage, ignore_errors=True)
else:
    # pacchetto: installatore (doppio clic) + cartella del programma
    stage = ROOT / "stage" / f"{APP}-{VERSION}-windows"
    shutil.rmtree(stage.parent, ignore_errors=True)
    shutil.copytree(dist / APP, stage / APP)
    for f in (ROOT / "packaging" / "windows").iterdir():
        shutil.copy2(f, stage / f.name)
    out = Path(shutil.make_archive(str(ROOT / f"{APP}-{VERSION}-windows"), "zip", stage.parent, stage.name))
print(f"{APP} {VERSION} (build {BUILD}) -> {out.name}")
