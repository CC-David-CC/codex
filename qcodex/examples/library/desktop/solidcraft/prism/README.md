# Prism · A colour dial in SolidCraft 0.79

Extract the whole folder and open [index.html](index.html) to explore the dial. The preview works offline. Six images show the actual model from two viewpoints. The section diagram uses the measured case and dial dimensions.

Use a fresh project folder with a copy of [Prism.sc](Prism.sc) for each exercise. Start QCodex with the SolidCraft tools. Use the Prism profile in Examples and Prefills or choose **Copy with guide** in the preview. The guide is public and contains no personal files. On a system with the Linux guide selector, one session can use this command.

```sh
QCODEX_GUIDE=solidcraft.prism qcodex --app solid
```

If you use the model online, QCodex sends your request, guide and relevant tool results to the selected service. The preview and the local checker run without an account.

| Exercise | What to look for |
| --- | --- |
| [Turn the dial](Turn.txt) | A positive 45° turn normally selects Orchid. Reverse Select first to reach Apricot at (32, 0) mm. Check that Apricot.sc reopens with the case fixed. |
| [Check the fit](Try-it.txt) | The original 93.70 mm dial gives a clearance range of 0.10 to 0.50 mm across the diameter. A 93.50 mm dial gives 0.30 to 0.70 mm. Check that Ready.sc keeps both saved volume measurements. |
| [Inspect a slice](Inspect.txt) | At Z = 10 mm the case diameters are 94 and 100 mm. The dial diameters are 8.50 and 93.70 mm. The case wall is 3 mm thick. Two tolerance frames reference datum A. Both resolve. |
| [Follow the energy](Power.txt) | The original motor passes both simulated moves. The same 18.393 µJ returns to the supply in each run. Only the accepting supply takes it back. Both runs report 779.326 µJ of winding heat. |

## See the two warnings

The normal turning exercise checks the motor from 0° before changing the angle. The accepting supply takes back the returned energy. The warning check deliberately starts from a different saved position. Run the command below from this folder with Python 3.10 or later and a local SolidCraft CLI. Substitute the path on your machine. On Windows, use `py` and the path to `solidcraft-cli.exe`.

```sh
python3 verify.py /path/to/solidcraft-cli --design Reference/Apricot.sc --case turn
```

Read `simulation_notes`. The first warning explains that the motion profile starts at 0° while the saved joint is at 45°. The second says the supply cannot absorb 18.393 µJ. The motor can still pass its limits. The accepting supply removes only the second warning. Compare `recovery_notes`. Neither result establishes the temperature or safety of a real device.

## Check your work

```sh
python3 verify.py /path/to/solidcraft-cli --design Ready.sc --case fit
python3 verify.py /path/to/solidcraft-cli --design Apricot.sc --case turn
python3 verify.py /path/to/solidcraft-cli
```

The last command checks eight cases. It opens the starter and both references. It then rebuilds the 18 bodies, verifies that rebuild, tests the new diameter, compares both directions and combines the fit and turn. All generated designs stay in a temporary folder. The checks use the saved geometry, joint state, two measurements, worst-case clearance, section, wall thickness, datums and both power supply simulations.

The editable starting point is [Prism.sc](Prism.sc). [Build.json](Build.json) contains the construction steps. [Checks.json](Checks.json) contains the inspection commands. Keep the [Ready](Reference/Ready.sc) and [Apricot](Reference/Apricot.sc) answers in the Reference folder so they cannot be confused with your own results.
