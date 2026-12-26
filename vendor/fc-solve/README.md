# Bundled Freecell Solver

This folder contains the Windows x64 binary of **Freecell Solver 6.6.0**, used
by FreeCell Coach when the `FREECELL_PREFER_C_SOLVER` option is on (default).

## Official source

- Official site: <https://fc-solve.shlomifish.org/>
- Download: <https://fc-solve.shlomifish.org/download.html>
- Archive used: `freecell-solver-6.6.0-win64.msi`, SourceForge project
  `fc-solve` (<https://sourceforge.net/projects/fc-solve/files/fc-solve/>).
- Verified version: `libfreecell-solver version 6.6.0`.

## SHA-256

| File | SHA-256 |
|---|---|
| `fc-solve.exe` | `B96BF234F1D86FDAF22C9D5164F225BFE89F7E142C0D4B58608C94BBD2618205` |
| `libfreecell-solver.dll` | `DD7C159531577A0446AAE2301FA5EA560332E2A5EB8E43DEF356D9B9D33BC932` |

To check on Windows:

```powershell
Get-FileHash .\vendor\fc-solve\fc-solve.exe -Algorithm SHA256
Get-FileHash .\vendor\fc-solve\libfreecell-solver.dll -Algorithm SHA256
```

## License

Freecell Solver is distributed under the MIT/Expat license. See `COPYING` and
`AUTHORS` in this folder. The binary is provided as is, unmodified.
