# Build Catalog Setup 1.0.0

Use Windows x64, Python 3.12, PyInstaller and its Tk support. Run these commands from the Catalog repository.

    python -m PyInstaller --onefile --console --noconfirm --distpath build/setup/dist --workpath build/setup/host --specpath build/setup --name CatalogHost setup/catalog_host.py
    $catalogHost = (Resolve-Path -LiteralPath 'build/setup/dist/CatalogHost.exe').Path
    python -m PyInstaller --onefile --windowed --noconfirm --distpath build/setup/dist --workpath build/setup/wizard --specpath build/setup --name 'Catalog Setup' --add-binary "$catalogHost;." setup/catalog_setup.py

Catalog Setup.exe embeds CatalogHost.exe. The separate console helper is a build input. Run the wizard with --demo for simulated browser registration and temporary app folders. Use python -m unittest discover -s test -p test_export_setup.py for the setup and native-message regression checks.
