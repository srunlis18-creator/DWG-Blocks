# Native DWG / AutoCAD automation — implementation notes

Use a C# AutoCAD .NET add-in or another officially supported AutoCAD automation interface for:
- Opening a copy of the approved DWG/DWT template
- Importing the generated DXF or creating entities from the approved geometry model
- Inserting native DWG blocks from the block library
- Creating / copying layouts and viewports
- Setting page setup, plot device, paper size, plot style and scale
- Saving native DWG and publishing PDF

Do not hard-code a .NET target framework until the installed AutoCAD release is known. AutoCAD API compatibility varies by release. Ask the user for the exact AutoCAD year/version and bitness, then consult that release's official Autodesk .NET API documentation.

Keep the AutoCAD add-in separate from the Python geometry engine. Do not automate clicks by screen coordinates when a supported API exists.
