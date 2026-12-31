# Meridian for SolidCraft 0.78

Make a small desk sculpture taller without changing its footprint. The gold wire uses polar, cylindrical and spherical coordinates. One parameter controls the height of the post and the shape of the wire.

[Starter design](Meridian.sc?raw=true) · [Taller reference](Tall.sc?raw=true) · [QCodex guide](Guide.txt) · [Request](Try-it.txt) · [Build instructions](Build.json)

Use **SolidCraft 0.78** to edit the projects. Saving with an older version can remove the named measurements. These compact files rebuild their geometry on opening.

| Original | Tall |
| --- | --- |
| ![The coil at a rise of 40 mm](Views/Original-iso.png) | ![The stretched coil at a rise of 52 mm](Views/Tall-iso.png) |

## Try it

1. If you have the whole folder, open `index.html` in a browser. Switch between the front, top and isometric views. Each design is framed separately.
2. Put a copy of `Meridian.sc` in its own folder. Start the SolidCraft desktop profile of QCodex there. Supply `Guide.txt` as instructions and send the request in `Try-it.txt`.
3. Open `Afternoon.sc` and compare it with `Tall.sc`. Check that the original still opens at 40 mm and the new design has both named measurements.

The bottom of the coil stays at Z = 6 mm. The post and sun rise by 6 mm, and the coil stretches by 12 mm. The final move lifts the crown by the same 12 mm. The base radius is a separate value.

| Check | Original | Tall |
| --- | ---: | ---: |
| Rise | 40 mm | 52 mm |
| Overall height | 64.90 mm | 76.90 mm |
| Post volume | 251.33 mm³ | 326.73 mm³ |
| Base diameter | 52 mm | 52 mm |
| Closed bodies | 8 | 8 |

## Verify a file independently

Use Python 3.10 or newer and the actual path to your trusted SolidCraft 0.78 CLI. Run the following from this folder. On Windows you can use `py` and `solidcraft-cli.exe`.

```sh
python3 verify.py /path/to/solidcraft-cli
python3 verify.py /path/to/solidcraft-cli --design /path/to/Afternoon.sc --rise 52
```

The first command checks both saved designs, rebuilds the model from 32 commands, then saves and reopens variants at 52, 46 and 40 mm. The second checks your own file in a temporary folder. For an extra exercise, ask for a 46 mm rise and check for an overall height of 70.90 mm.

The checker uses the path equations to estimate the volumes of three round wires. It checks each against the measured solid within 0.01 mm³. It also checks the wire endpoints, vertical bounds within 0.005 mm, the other five bodies, both retained measurements and the original file contents. These are modeling checks for this example.
