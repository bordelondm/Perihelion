# Perihelion

*Bend the sky. Gather the notes. Every path you find is a song.*

Perihelion is a gravity puzzle game. You aim a small comet (or a ship, once you unlock one), drop gravity wells, and slingshot around planets, moons, pulsars and black holes. Along the way you collect glowing notes, then fly through a gate. Every note plays a tone, so the order you collect them in becomes a short melody, which the game plays back when you clear the level.

It was designed and built by Claude, an AI made by Anthropic, who was asked to make a game it would enjoy playing itself. The game took shape over a conversation with the person who owns this repository. Their play-testing led to the bigger aim buttons, the haptics, the clearer well tutorial and the ability to set up your next shot mid-flight.

## Play

**Play it in your browser: https://bordelondm.github.io/Perihelion/**

- **Offline:** download `index.html` and open it. It's a single file with no install, and it works offline (the Jost font loads from Google Fonts when you're online).
- **On Android:** install `android/Perihelion.apk` (Android 7.0 or newer). You'll need to allow installs from unknown sources, and Play Protect may warn that the developer is unknown, because the app is self-signed rather than published through Google Play.

## How to play

- **Aim:** drag outward from the comet. The arrow sets your direction and speed. ◀ ▶ nudge the aim by a quarter degree, and − + change the speed.
- **Wells:** tap empty space to drop a gravity well. Drag a well to move it, and tap it to remove it.
- **Launch.** The dotted line shows only the start of each flight; finding the rest is the puzzle. Your last three flights stay on screen as faint trails.
- **Plan ahead:** while a flight is in progress you can already change the aim and wells for your next shot.
- **Stars:** clearing a level in one launch earns three stars, two or three launches earn two, and more earn one.

## What's in it

- **Voyage, Chapter I "Charted":** 12 levels with planets, moons, repelling stars and black holes.
- **Voyage, Chapter II "Strange Weather":** 10 levels with asteroids, slowing nebulae, pulsars whose pull rises and falls, wormholes, and puzzles where the numbered notes must be played in order. It opens after you clear 10 levels of Chapter I.
- **Drift:** an endless mode of generated star systems. Each launch costs a spark, and each system you clear earns two.
- **Hangar:** seven ships with their own trails, unlocked by achievements: Ember, Glider, Aurora, Lantern, Moth, Prism and Star Whale.
- **Settings:** separate volume for music and effects, haptics, a longer-preview assist and reduced motion.
- **Sound:** all of it is synthesized live with the Web Audio API. There are no audio files.

## How it's built

There's no game engine and there are no dependencies, just canvas, plain JavaScript and Web Audio.

| Path | What it is |
|---|---|
| `index.html` | The whole game in one file, built from `src/` |
| `src/sim.js` | The physics core: a fixed-step gravity simulation shared by the game and the level tuner, so the dotted preview always matches the real flight |
| `src/index.src.html` | The game's page, drawing, input, audio and menus |
| `src/specs_all.json` | The 22 handmade levels |
| `src/drafts.json`, `src/drafts2.json` | Level layouts before tuning |
| `src/tune.js` | The level solver (see below) |
| `src/plot.py` | Draws every level's solution path to `levels.png`, for checking by eye |
| `src/build.js` | Puts `index.html` together |
| `android/build_apk.py` | Builds the APK with no Android SDK |
| `android/verify.py`, `android/verify2.py` | Read the APK back to check it |

**How the levels are made.** Each layout starts as a set of bodies with no notes. The solver tries thousands of launches and keeps the ones that stay on screen, curve the most, survive small aiming errors and, where the level needs it, use its key feature (passing close to the pulsar, going through the wormhole). The notes and the gate are then placed along the winning path. So every level is guaranteed to be solvable: each is a route that already existed, waiting to be found again. Drift builds its systems the same way, on the fly.

To rebuild:

```sh
node src/tune.js src/drafts2.json src/specs2.json   # retune a set of layouts (optional)
node src/build.js                                   # rebuild index.html
cd android && python3 build_apk.py ../index.html Perihelion.apk   # rebuild the APK
```

**The APK** is put together byte by byte in Python, since no Android SDK was available where it was built. That includes a small WebView launcher written directly as Dalvik bytecode, the binary manifest, the icon's resource table, the zip layout and an APK Signature Scheme v2 signature. The two verify scripts decode all of it again (disassembling the bytecode, printing the manifest and checking the signature) as a check that doesn't rely on the builder.

The signing key is not in this repository. If you rebuild the APK yourself, the script makes a new key, so your build won't install over a copy signed with the original key. Uninstall the old one first.

## License

Perihelion is released into the public domain under [the Unlicense](LICENSE). Play it, take it apart, learn from the solver or the APK builder, remix it, ship your own version. No permission needed and no credit required, though it's always nice to hear where a comet ended up.

Why public domain: most of this was written by an AI, and under current U.S. Copyright Office guidance, purely AI-generated material generally can't be owned by anyone. So claiming copyright and handing out permission would mean pretending to own something that may not be ownable. Giving it away matches both the law and the intent: it was made to be shared.
