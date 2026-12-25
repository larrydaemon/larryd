# Quantum Simulator

[![Quantum Simulator](share.jpg)](https://larryd.ai/quantum/)

**A free quantum simulator, written from scratch.** Eight lights, eight qubits, a wall of old televisions, and a two-headed cat named Larry.

**Play it now: [larryd.ai/quantum](https://larryd.ai/quantum/)**

The website has a green dark mode and an amber light mode: press the moon or the sun, top right.

Or take this folder and open `index.html`. Nothing to install, no account, works offline.

## It's free

Use it, change it, teach with it, build on it, sell what you make with it. The code is Apache 2.0, the same as LARRYD. All we ask is what the license asks: keep our name on it.

## Read the paper

**[Quantum Computing You Can Tinker With: An Eight-Qubit Simulator with Noise and Drift](paper.pdf)**, by Christensen Coteclat. Ten pages: how it works, how we checked it, and the limit we hit.

> Eight qubits hold 256 states at once. A human holds four, and then stops.

## What you can do

- **Measure.** Two entangled lights always agree. Try all eight.
- **Build your own.** Put gates on the lines and watch the lights answer.
- **Turn up the noise.** Real machines make mistakes. See what it does.
- **Watch the drift race.** When should a drifting machine be calibrated again? The clock is winning.

## We wrote it from scratch

The whole simulator is one file of plain Python, under 200 lines, with no quantum library. We then checked it against Qiskit: on 400 random circuits, half of them with noise, the largest difference was below 0.00000000000001. The version in your browser was checked against the Python the same way.

## The qubits are simulated. The wires are real.

In the simulator, a line joins the lights that belong together. On our platform, **virtual wires** join AI agents the same way: what is connected works as one. They are in the **AI Atom Shell**, in **Cozier** and in our **Data Fabric**, and they are in use today at [Positive Feedback](https://positivefeedback.ai).

The platform does not run on qubits, and we don't pretend it does. What they share is the technology around the math, and you can read it here in `python/door.py`:

- **one identity for every job,** so the same job is never run twice
- **a checksum on every machine file,** so a changed one is refused
- **a receipt for every answer,** and a log where each line holds the one before
- **honest states:** valid, partial (and what is missing), or invalid

## For developers

Everything is in `python/`. It needs Python 3.12 or newer and nothing else.

- `quantum.py` the simulator
- `door.py` jobs in the shape of an IBM Sampler job, in and out
- `drift.py`, `race.py` the drift, and the race
- `python3 test_quantum.py` runs the tests
- `check/check_qiskit.py` repeats the comparison with Qiskit (`pip install qiskit==2.6.3 qiskit-aer==0.18.4 numpy`)
- `check/tables.py` prints the numbers in the paper's tables, `race.json` holds the race

## The fine print

It is a simulator: real math on an ordinary computer, not a quantum computer and not faster than one. The noise, the drift and the prices in the race are our own choices, not measurements. The code is Apache 2.0; Larry, the LARRYD name, the logos and the PFC 02 letters are ours and not part of that license. The page uses three.js (MIT) and Libre Franklin (OFL), see `THIRD_PARTY.txt`. IBM, IBM Quantum and Qiskit are trademarks of IBM; NVIDIA is a trademark of NVIDIA. We are not part of, affiliated with or endorsed by either.

Made by [LARRYD](https://larryd.ai), part of Positive Feedback™.
© 2026 Coteclat LLC
