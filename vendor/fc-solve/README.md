# Freecell Solver fourni

Ce dossier contient le binaire Windows x64 de **Freecell Solver 6.6.0**,
utilisé par FreeCell Coach lorsque l'option `FREECELL_PREFER_C_SOLVER` est
active (valeur par défaut).

## Source officielle

- Site officiel : <https://fc-solve.shlomifish.org/>
- Téléchargement : <https://fc-solve.shlomifish.org/download.html>
- Archive utilisée : `freecell-solver-6.6.0-win64.msi`, projet SourceForge
  `fc-solve` (<https://sourceforge.net/projects/fc-solve/files/fc-solve/>).
- Version vérifiée : `libfreecell-solver version 6.6.0`.

## SHA-256

| Fichier | SHA-256 |
|---|---|
| `fc-solve.exe` | `B96BF234F1D86FDAF22C9D5164F225BFE89F7E142C0D4B58608C94BBD2618205` |
| `libfreecell-solver.dll` | `DD7C159531577A0446AAE2301FA5EA560332E2A5EB8E43DEF356D9B9D33BC932` |

Vérification sous Windows :

```powershell
Get-FileHash .\vendor\fc-solve\fc-solve.exe -Algorithm SHA256
Get-FileHash .\vendor\fc-solve\libfreecell-solver.dll -Algorithm SHA256
```

## Licence

Freecell Solver est distribué sous licence MIT/Expat. Voir `COPYING` et
`AUTHORS` dans ce dossier. Le binaire est fourni tel quel, sans modification.
