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

You need Windows 10 or 11, with Windows set to English. It was made and tested at 1920 x 1080.

1. **Install Python 3.13 and Git.** Open the Start menu, type `PowerShell`, open it, and run these one at a time:

   ```powershell
   winget install -e --id Python.Python.3.13
   ```

   ```powershell
   winget install -e --id Git.Git
   ```

2. **Close PowerShell and open it again**, so it notices what you installed.

3. **Download the checker** into your user folder:

   ```powershell
   git clone https://github.com/DJKieranl29/br-ticket-checker.git "$HOME\br-ticket-checker"
   ```

   Use this instead of GitHub's "Download ZIP" button. A ZIP copy can't update itself.

4. **Open the folder:**

   ```powershell
   explorer "$HOME\br-ticket-checker"
   ```

5. **Double-click `start.bat`.** The first start takes a minute or so while it sets itself up. After that it opens in a few seconds.

6. **Open British Railway.** A small panel appears at the bottom right of the game, next to the valid ticket types.

To close it, click the **X** on the panel. To remove it, delete the folder.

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
| **Wrong?** on the panel | Marks the ticket you're on as one the checker got wrong. Click again to undo |
| **Cog** on the panel | Opens tickets, journeys, timings and settings |
| **X** on the panel | Closes the checker |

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
- **Journeys:** your past journeys.
- **Timings:** how long each run and stop takes.
- **Settings:**

| Setting | What it does |
| --- | --- |
| Beep when valid / invalid | Turns each sound on or off |
| Boxes, arrow, pulse, colour | How it points out what's wrong |
| Keys | Turns Q and E on or off |
| Remind me of the keys | Shows the keys after 7 seconds on a ticket |
| Panel position | Bottom right or top right |
| Say when to check tickets | The journey advice |
| Stop me checking tickets while guarding | The alarm and covered button |
| Alarm sound if I try | The alarm's sound only |
| Be back at the doors | How long before arriving it warns you |
| New train | Press this if you change service and it hasn't noticed |
| Update by itself | Automatic updates |
| Check now / Update now | Looks for an update, or installs one |

## Updates

It updates itself from this page when it starts, and once Roblox has been closed for a minute. It never restarts while Roblox is open unless you press **Update now**. If a new version won't load, it goes back to the one that worked. `updates.log` says what happened.

Automatic updates mean it runs new code from this page without asking. Turn off **Update by itself** if you'd rather choose.

## Privacy

It sends nothing about you anywhere. The only connection it makes is to GitHub for updates, and to Python's package site for setup and the parts it needs.

It keeps a full picture of the game for each ticket in the `tickets` folder on your PC, which can include the game's chat and other players' names. It keeps the last 500, plus any mistakes. Delete the `tickets` folder and `tickets.json` with the checker closed to clear them.

## If something's wrong

- **Nothing appears:** make sure the game is open and not covered by another window.
- **"Waiting for Roblox":** it can't see the game window.
- **It can't read tickets:** use 1920 x 1080 and make sure Windows has English installed under Settings > Time & language.
- **It thinks you're on another train:** press **New train** in Settings.
- **Setup failed:** check you have Python 3.13, then run `start.bat` again.
- **Reader error:** `log.txt` in the folder says what happened.

## For developers

- Sounds are `valid.wav`, `invalid.wav` and `alarm.wav`.
- It learns Fourthcard colours (`card_colours.json`) and station codes (`station_codes.json`) as you play. Delete either to start again.
- Your own files (settings, tickets, journeys, timings, learned codes and logs) are ignored by git and never replaced by an update. It won't update over program files you've edited.
- Tests: `.venv\Scripts\python test_checker.py`, and the same for `test_trip.py`, `test_store.py`, `test_keys.py` and `test_update.py`.
