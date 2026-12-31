# British Railway ticket checker

A helper for guards in **British Railway** on Roblox. It reads the ticket on your screen, compares it with the timetable and the valid ticket types, and tells you **VALID**, **INVALID** (and what's wrong) or **CHECK**.

> [!WARNING]
> **Use this at your own risk. If you get banned, kicked, demoted or punished in any other way, that is not my fault or my responsibility.**
>
> - This is an unofficial fan project. It isn't made, approved or supported by British Railway or Roblox, and nobody has said it's allowed.
> - It only reads your screen. It doesn't inject into Roblox, change its files or read its memory.
> - **The Q and E keys do click the game's ticket buttons for you**, one click per press. The game's staff could see that as a macro. To avoid it, turn **Keys** off in Settings and click the buttons yourself.
> - Check the game's rules, or ask its staff, before you use it. If you aren't sure, don't use it.
> - It makes mistakes. Every ticket is your decision.
> - It comes with no warranty of any kind.

## Setup

You need Windows 10 or 11 set to English, or a [Mac](#setup-on-a-mac) with macOS 14 or later. It works out your screen size by itself, from 720p to 4K, full screen or in a window. It was made at 1920 x 1080, so that is the best tested. You don't need Python or anything else.

### Setup on Windows

1. **[Download br-ticket-checker.exe](https://github.com/DJKieranl29/br-ticket-checker/releases/latest/download/br-ticket-checker.exe)** and put it somewhere you'll keep it, like your Desktop.
2. **Double-click it.** Windows will probably say it "protected your PC". That's because the file isn't signed with a paid certificate, so Windows doesn't know who made it. If you're happy to run it, click **More info**, then **Run anyway**. If you aren't, don't: all the code is on this page, and you can [run it from the code](#running-it-from-the-code) instead.
3. **Wait for it to start.** A "Ticket checker" box shows while it loads. The first time can take up to half a minute while Windows scans it. The first time, it offers a shortcut, asks if you're a guard or a driver, then shows you how it works with a pretend game to try things in.
4. **Open British Railway.** A small panel appears at the bottom right of the game, next to the valid ticket types.

Only download it from this page. If your antivirus blocks it, don't turn the antivirus off: run it from the code instead.

To close it, click the **X** on the panel. To remove it, delete the exe and the `BR Ticket Checker` folder (see [Your files](#your-files)).

### Setup on a Mac

> [!NOTE]
> **The Mac version is new and hasn't been tried in the real game yet.** It passes its tests on real Macs with a pretend game screen. If something doesn't work, [tell me here](https://github.com/DJKieranl29/br-ticket-checker/issues).

1. **Download the right one.** Click the Apple menu, then **About This Mac**, to see which you have:
   - Chip says Apple M1, M2 or later: **[br-ticket-checker-mac-apple.zip](https://github.com/DJKieranl29/br-ticket-checker/releases/latest/download/br-ticket-checker-mac-apple.zip)**
   - Processor says Intel: **[br-ticket-checker-mac-intel.zip](https://github.com/DJKieranl29/br-ticket-checker/releases/latest/download/br-ticket-checker-mac-intel.zip)**
2. **Unzip it** and drag **Ticket checker** into your Applications folder.
3. **Open it.** macOS will say it can't check it, because it isn't signed with a paid certificate. If you're happy to run it, click **Done**, open **System Settings > Privacy & Security**, scroll down and click **Open Anyway**. If you aren't, don't.
4. **Allow what it asks for**, in System Settings > Privacy & Security:
   - **Screen Recording** lets it read the game. It can't work without this.
   - **Accessibility** and **Input Monitoring** are only for the Q and E keys. Leave them off to click the buttons yourself, and turn **Keys** off in Settings so it stops asking.
5. **Close it and open it again**, then open British Railway. The panel appears at the bottom right of the game.

There's no Dock icon while it runs. It updates itself, as long as it's in your Applications folder.

**Coming from 1.9.2 or older?** Download it by hand this once, and replace the old app. macOS will ask you to allow it again. If it's already in one of those lists, remove it with the minus button first. Later updates should keep your permissions.

## Your first shift

1. Join a train as the guard and keep the **Schedule** box (bottom left) open, so it can read the stops.
2. If the timetable is too long to fit, scroll it from top to bottom once. The panel says when it needs this.
3. Open a passenger's ticket and wait for the beep.
4. Read the result:

| Panel | Meaning | What to do |
| --- | --- | --- |
| **VALID** (green) | Everything matches | Accept it |
| **INVALID** (red) | Says what's wrong and puts a box around it | Click inside the box, then reject |
| **CHECK** (amber) | It couldn't read something or isn't sure | Look yourself, or move a card that's covering another |

Smartcards: tap the card to scan it first. It then reads the details that pop up.

## Controls

| Control | What it does |
| --- | --- |
| **E** | Clicks Accept, Reject or Kick, whichever is showing. It won't accept a ticket marked INVALID: pick what's wrong first, or click Accept with the mouse if you disagree |
| **Q** | Clicks Cancel |
| **Wrong?** on the panel | Marks the ticket you're on as one the checker got wrong, and offers to report it on GitHub with the details filled in. Click again to undo |
| **Cog** on the panel | Opens tickets, journeys, timings and settings |
| **X** on the panel | Closes the checker |
| **Restart** at the bottom of the menu | Closes the checker and opens it again |

Q and E only work with the game in front and a ticket open. Wait for the result before pressing E. Don't type in the game's chat with a ticket open.

## What it checks

- **Ticket type:** against the valid types at the bottom right.
- **Stations:** whether your train calls at both of them.
- **Date:** "Valid On" is that date only. "Valid Until" is up to the end of that date.
- **Class:** whether a First Class ticket is needed where you are.
- **Fourthcard:** whether it's shown, matches the ticket and is in date.

## Guarding

- While a door or driver message shows at the top of the screen, you're guarding. Opening a ticket then sets off an alarm and covers the Accept, Reject or Kick button. Cancel still works.
- At the first stop you can check tickets while the doors are open, until it's nearly time to leave.
- It times each run and each stop, then says when to check tickets and when to be back at the doors. Until it has timed a run it goes by the timetable and says "about".
- "Ticket Falsely Accepted" messages are saved on the ticket they're about.

## The window (cog)

- **Tickets:** every ticket you've checked, with a picture, what was read and why it got its result. Mark mistakes and add notes here.
- **Journeys:** your past journeys: where each train ran from and to, its stops, how many passengers you checked, valid and invalid, and the points you earned. A summary of the trip pops up once you've been guarding at the last stop for 20 seconds. Points are read from the counter at the top right of the game, so keep it uncovered.
- **Timings:** how long each run and stop takes.
- **Tutorials:** do the Guard or Driver tutorial again, or **How to guard**, which takes you through a whole stop from getting to your local door to leaving the platform. There's also one for putting it right if you've moved your HUD.
- **Debug:** see what it reads, and [put it right](#if-it-reads-something-wrong).
- **Credits:** who made it.
- **Settings:**

| Setting | What it does |
| --- | --- |
| Beep when valid / invalid | Turns each sound on or off |
| Boxes, arrow, pulse, colour | How it points out what's wrong |
| Keys | Turns Q and E on or off |
| Remind me of the keys | Shows the keys after 7 seconds on a ticket |
| Ticket machine | [Sell passengers a pretend ticket](#roleplay-ticket-machine) when theirs is invalid. Off unless you turn it on |
| Panel position | Bottom right or top right |
| Say when to check tickets | The journey advice |
| Mode | Guard or Driver. It asks each time it starts, and you can switch at any time |
| Shortcut | Puts one on your desktop, or helps you pin it to the taskbar (the Dock on a Mac) |
| Driver mode | How far from a station the card comes up (0.40 miles to start with), where it goes, its size, what it shows, and the sound. Choose your own .wav or .mp3 if you like |
| Remind me to scroll the timetable | A message until every stop has been read |
| Summary of the trip | The totals at the end of each route |
| Stop me checking tickets while guarding | The alarm and covered button |
| Alarm sound if I try | The alarm's sound only |
| Be back at the doors | How long before arriving it warns you |
| New train | Press this if you change service and it hasn't noticed |
| Update by itself | Automatic updates |
| Check now / Update now | Looks for an update, or installs one |

## Roleplay ticket machine

**This is only for show. You don't earn anything from it, and nothing changes in the game.**

Turn on **Ticket machine** in Settings. When a passenger's ticket is invalid, or they don't have one, the panel gets a **Sell them a ticket** button.

1. Pick where they're going and what sort of ticket. It starts from what was on their old one, and only sells types that are valid at the time.
2. Press **Sell ticket**, then **Card** or **Cash**. The prices are made up.
3. The ticket prints. Then reject their old ticket, or kick them off, in the game as usual.

Drag the machine to move it. The checker ignores whatever is behind it, so keep it off the passenger's ticket.

## Updates

**On Windows,** it updates itself from this page's [releases](https://github.com/DJKieranl29/br-ticket-checker/releases) when it starts, and once Roblox has been closed for a minute. It never restarts while Roblox is open unless you press **Update now**. An update can take a minute, and the starting box says what it's doing. Each one is checked and test-run before it replaces the old version. If it doesn't work, you stay on the one you have.

While you play, a small message tells you when there's an update, with **Update now** and **Dismiss**. It goes after 30 seconds and comes back every 30 minutes.

Automatic updates mean it runs new code from this page without asking. Turn off **Update by itself** if you'd rather choose.

## Your files

Your settings, tickets, journeys, timings and logs are in one folder. To open it, press **Windows + R**, paste this and press Enter:

```
%LOCALAPPDATA%\BR Ticket Checker
```

On a Mac, click **Go > Go to Folder** in Finder and paste this:

```
~/Library/Application Support/BR Ticket Checker
```

Updates never touch it. To use your own sounds, put a `valid.wav`, `invalid.wav` or `alarm.wav` in there.

## Privacy

It sends nothing about you anywhere. The only connection it makes is to GitHub, for updates, the changelog and the list of stations. Nothing is reported unless you send it yourself.

It keeps a full picture of the game for each ticket in the `tickets` folder with [your files](#your-files), which can include the game's chat and other players' names. It keeps the last 500, plus any mistakes. Delete the `tickets` folder and `tickets.json` with the checker closed to clear them.

## If it reads something wrong

You can show it where things are on your screen.

1. Click the cog, then **Debug**, then **Show it over the game**.
2. Pick what to check: **Timetable**, **Ticket**, **Valid types**, **Buttons**, **Message**, **Points** or **Driver**. It shows where it's looking and what it reads there. Green is good, amber or red isn't. The thing has to be on screen, so open a ticket to check the ticket or the buttons.
3. If it's wrong, press **Draw it** and drag a box round the real thing. Right-click if you change your mind. It only keeps your box if it can read what's in it, so you can't make things worse. A ticket or timetable box can be loose, but draw the others right to the edges.
4. Press **Done**. It remembers, even if you resize the game. **Put back** undoes the one you're on.

For the timetable you can also press **Find it** to have it look for itself, drag the bar to move the box, or drag the purple corner to resize it. The empty part at the top is fine: a longer timetable fills it.

It knows every station in [this list](stations.txt), so most misread names are put right by themselves. Is a station missing? [Tell me](https://github.com/DJKieranl29/br-ticket-checker/issues/new?template=problem.yml).

If it's still getting a station's name wrong, click that station in the **Debug** tab, type the right name and press **Save**.

Still stuck? [Tell me here](https://github.com/DJKieranl29/br-ticket-checker/issues/new?template=problem.yml), and please add a picture.

## Report a problem

**Please add a picture.** Seeing what you saw is by far the quickest way for me to fix it.

- **It got a ticket wrong:** press **Wrong?** on the panel and pick what it should have been. Or, later on, click the cog, then **Tickets**, pick the ticket and press **Report it**. It opens the report page with the details filled in, and a folder with the picture. Drag the picture into the page.
- **Anything else:** [fill this in](https://github.com/DJKieranl29/br-ticket-checker/issues/new?template=problem.yml) with a screenshot of the whole game window.

You need a free GitHub account. Reports are public. The picture from **Report it** has the chat and player list covered up, but check it for other players' names before you send it.

[What's changed in each version](CHANGELOG.md) is also in the **Changelog** tab.

## If something's wrong

- **Nothing appears:** make sure the game is open and not covered by another window.
- **"Needs your permission" (Mac):** allow Screen Recording as in the [Mac setup](#setup-on-a-mac), then close it and open it again.
- **Q and E do nothing (Mac):** allow Accessibility and Input Monitoring, then close it and open it again.
- **"Waiting for Roblox":** it can't see the game window.
- **It can't read tickets:** [show it where they are](#if-it-reads-something-wrong). If that doesn't help, try the game at 1920 x 1080, and make sure Windows has English installed under Settings > Time & language.
- **It thinks you're on another train:** press **New train** in Settings.
- **"Already open":** it's running, so look at the bottom right of the game. If you can't see it, end `br-ticket-checker.exe` in Task Manager.
- **Reader error:** `log.txt` in [your files](#your-files) says what happened.

## Running it from the code

These steps are for Windows. This does the same thing without the exe. It updates from the code on this page.

1. Install Python 3.13 and Git. In PowerShell, run these one at a time, then close PowerShell and open it again:

   ```powershell
   winget install -e --id Python.Python.3.13
   ```

   ```powershell
   winget install -e --id Git.Git
   ```

2. Download it. Don't use "Download ZIP", as a ZIP copy can't update itself:

   ```powershell
   git clone https://github.com/DJKieranl29/br-ticket-checker.git "$HOME\br-ticket-checker"
   ```

3. Open the `br-ticket-checker` folder in your user folder and double-click `start.bat`. The first start takes a minute or so.

Your files are kept in that same folder.

## For developers

- **To release a version:** change `version.py`, commit, then push a tag that matches, like `v1.0.1`. GitHub tests it, builds the exe and publishes it. Everyone using the exe then gets it automatically.
- **The parts that differ between computers** are in `win.py` and `mac.py`.
- **To build the exe yourself:** `.venv\Scripts\pip install pyinstaller`, then `build.bat`.
- It learns Fourthcard colours (`card_colours.json`) and station codes (`station_codes.json`) as you play. Delete either to start again.
- When run from the code, your own files are ignored by git, and it won't update over program files you've edited.
- Tests: `.venv\Scripts\python test_checker.py`, and the same for `test_trip.py`, `test_store.py`, `test_keys.py`, `test_update.py` and `test_game.py`, which reads a pretend game screen. `test_mac.py` runs the whole thing on a Mac.
