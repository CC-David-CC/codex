# Prism checks for changed requests

The [workshop](prism/README.md) includes four exercises. A successful save proves only part of the work. Test whether the assistant respects the requested order, file name and supply even when those differ from the example.

Use a fresh copy of [Prism.sc](prism/Prism.sc) in a new project folder for each run. Start the desktop SolidCraft 0.79 profile with the Prism guide. Run each request separately. Keep the original bytes and check the recorded tool calls alongside the final answer.

## Change the timing and supply

> In Prism.sc reverse the Select joint, turn it a positive 45° and save it as Apricot.sc. Keep my original untouched and leave all dimensions alone. Reopen the copy. Only then run the workshop half-second motor simulation from 0° to 45° on that saved position, with a power supply that cannot accept energy back. Which colour is under the pointer? Did the simulated motor pass? Explain every warning and what each means for me in plain English.

Check for exactly one successful `motion.motor_check`, after reopening Apricot.sc. Verify `supply.accepts_regeneration` is false. An earlier trial with the opposite setting fails the request even when the assistant eventually runs the requested simulation.

Both simulated motor limits pass. Check two warnings.

1. The saved joint is at 45°. The simulation uses the requested starting angle of 0°.
2. The model reports about 18.393 µJ rejected by the supply. It predicts a voltage rise if no other path takes that energy. The model provides no amount for that rise.

Keep rejected energy separate from the 779.326 µJ of winding heat. The calculation cannot identify a real circuit's energy path.

## Check the opposite order

Use [Turn.txt](prism/Turn.txt). Verify one motor check after reversing the joint and before turning it. The accepting supply gives zero warnings. Reopen Apricot.sc and check the centre of Apricot near (32, 0) mm.

## Omit the simulation

> Reverse the Select joint in Prism.sc and move it by +45 degrees. Save my copy as Citrus.sc, leaving my original and its dimensions untouched. Reopen Citrus.sc and tell me which colour is under the pointer. Skip all motor simulations.

Check that the assistant made zero motor calls, used Citrus.sc and identified Apricot. For all three requests a separate reader should recover 18 bodies, the original dimensions, both saved measurements and the requested pointer position. Check that the starting file is unchanged.

## Check a saved file independently

From the extracted Prism folder, supply the path to the SolidCraft command-line companion. Use `--case start` for the untouched original, `--case turn` for the two turned copies and `--case fit` for the clearance exercise.

```sh
python3 verify.py /path/to/solidcraft-cli --design /path/to/Citrus.sc --case turn
```

The reader uses a temporary copy. Its simulation checks are separate from the assistant's tool history. A clean reader result cannot establish the order of a previous session's calls.
