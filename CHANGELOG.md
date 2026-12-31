# Changelog

The Changelog tab in the ticket checker shows this page.

## 1.10.3 - 31 Dec 2026

- **Better:** the trip summary comes up once you've been guarding at the last stop for 20 seconds, instead of waiting for the door messages to finish.

## 1.10.2 - 31 Dec 2026

- **New:** a guide for when you've moved your HUD. It shows you how to move the places it looks at, then takes you to your own game to do it.
- **New:** a **Tutorials** page in the menu behind the cog, so you can do **How to guard** or the guard and driver tutorials again at any time.

## 1.10.0 - 31 Dec 2026

- **New:** a tutorial the first time you use guard or driver mode, with a pretend game to try things in.
- **New:** **How to guard**, which takes you through a whole stop, from getting to your local door to leaving the platform. It's at the end of the guard tutorial and in Settings.
- **New:** **Wrong?** on the panel now offers to report the ticket on GitHub, with the details filled in.
- **New:** it offers a shortcut on your desktop, and helps you pin it to the taskbar (or the Dock on a Mac).
- **Better:** the overlay puts itself back on top if another always-on-top program gets over it.

## 1.9.3 - 30 Dec 2026

- **New:** use your own sound when you're nearly at a station or passing point. Pick a .wav or .mp3 under **Driver mode** in Settings.
- **Mac: updates now install by themselves,** and **Update now** works. You need to download this version by hand first, and allow it again once. After that your permissions should stay.
- **Fixed:** "can't read the station" on some paper tickets, mostly on Macs and other screen sizes, as the left edge was cut off.
- **Fixed:** the normal panel coming back over the screen in driver mode on slower computers.
- **Mac, fixed:** not finding updates because it "Couldn't reach GitHub".

## 1.9.2 - 30 Dec 2026

- **New:** the driver card turns green at a platform, and shows when you leave and where's next.
- **Fixed:** the last distance staying up once you've stopped, and the wrong station after "Then".
- **Fixed:** half minutes, like 03:32½, not being read.

## 1.9.1 - 30 Dec 2026

- **Fixed:** the driver card could show the station after next with the next station's miles, if it couldn't read the next one's time.

## 1.9.0 - 30 Dec 2026

- **New: pick Guard or Driver** when it starts, and switch whenever you like: the small button on screen in driver mode, the arrows on the driver card, or the side of the main window.
- **New driver card,** showing the station, platform, how long you've got or how late you are, how far it is, and the station after.
- **New driver settings:** how far out it comes up, where it goes, its size, a chime, and what it shows.
- **Fixed:** due times being misread for stations you're only passing, like 03:14 as 03:74.
- In driver mode it stops looking for tickets, so it does less work.

## 1.8.0 - 30 Dec 2026

- **New: driver mode.** When you're driving, the panel stays hidden and comes up within 0.40 miles of a station, above the box that says what's next. Turn it off in **Settings**.
- **New:** if you've moved that box, draw round it in **Debug**, under **Driver**.

## 1.7.0 - 30 Dec 2026

- **New look.** The window has a menu down the side, summary boxes at the top of the pages, and proper switches in **Settings**.
- **New: trip summary.** At the end of each route it shows your points, passengers, valid and invalid tickets, stops and times.
- **New:** total passengers for each journey, in **Journeys**.
- **New:** a small message when there's an update, with **Update now** and **Dismiss**. It stays for 30 seconds and comes back every 30 minutes until you update.
- **New:** if the timetable hasn't been read in full, it reminds you to open it and scroll through it.
- **Fixed:** the red **GUARDING** cover sits exactly over the Accept button on every screen size.

## 1.6.5 - 30 Dec 2026

- **Fixed:** a good Off-Peak ticket could be called invalid when "Off-Peak" was read with a letter wrong, mostly in a small window on an Intel Mac.
- **Fixed:** the **Q** and **E** keys on other screen sizes. They now find the buttons by themselves, and still work when the red Reject button is faded.
- The Intel Mac download is back. There wasn't one for 1.6.4.

## 1.6.4 - 30 Dec 2026

- **New: works on different screen sizes.** The game draws its tickets and boxes bigger or smaller depending on your screen, so it now measures that by itself. Tested from 720p to 4K, 1440p, ultrawide, and in a window.
- **Fixed:** "can't read the date" or "can't read the station" on tickets that are perfectly clear, mostly on 1440p screens and Macs.
- **Fixed:** guarding messages shown with wrong letters, like "Vait until train has cleare( the station".
- **Fixed:** after drawing a box round a ticket in **Debug**, it could get stuck reading.

## 1.6.3 - 30 Dec 2026

- **New:** a **Restart** button at the top right of the window (press the cog).

## 1.6.2 - 30 Dec 2026

- **Fixed:** on trains where the guard panel is at the top of the screen, messages like "Doors open" are lower down. It now looks there too.
- **Fixed:** it could end up a stop behind. It now follows the stops the game crosses out, so if it misses one it puts itself right.

## 1.6.1 - 30 Dec 2026

- **Fixed:** a ticket could be called invalid if the end of its type was cut off, like "Anytime Day Retur".
- **Mac:** the Intel app is back. The last few versions didn't have one.

## 1.6.0 - 29 Dec 2026

- **New: a ticket machine, for roleplay.** Turn it on in **Settings**, then press **Sell them a ticket** when a passenger's ticket is invalid. Pick the ticket, take a pretend payment and it prints. It's just for fun: you don't earn anything, and the game doesn't know about it.

## 1.5.1 - 29 Dec 2026

- **It knows every station now.** Misread names like "Lcaton" are put right, even on stops that have been crossed out. If a name isn't like any station, it says **CHECK** instead of guessing.
- **Fixed:** whose train it is could be counted as a stop.
- **New stations** can be added to [the list](https://github.com/DJKieranl29/br-ticket-checker/blob/main/stations.txt) on GitHub, and everyone gets them without an update.

## 1.5.0 - 29 Dec 2026

- **New look for the panel.** It's shaped like a ticket, with a big coloured end you can read out of the corner of your eye. It shows where the ticket is from and to, what's wrong with it, and which keys to press.
- **New starting screen.** It shows what it's doing, and has buttons for GitHub, reporting a problem and what's new.
- **New Changelog tab.** Click the cog, then **Changelog**, to see what's changed in each version. It comes straight from GitHub.
- **Easier to report a problem.** Pick a ticket it got wrong in the **Tickets** tab and press **Report it**. It opens the report page and gives you the picture to drag in, with the chat covered up.

## 1.4.1 - 29 Dec 2026

- **Fixed:** drawing a big box round a ticket in **Debug** could stop it reading any tickets. If that happened to you, this puts it right by itself.

## 1.4.0 - 29 Dec 2026

- **New:** if it reads something wrong, you can draw a box round the real thing on your screen: the timetable, ticket, valid types, buttons, message or points. Click the cog, then **Debug**.

## 1.3.1 - 29 Dec 2026

- **New:** a Credits tab.
- **Mac:** it can find small timetables, and the Mac version is back.

## 1.3.0 - 29 Dec 2026

- **New:** if it can't read your timetable, you can see where it's looking and put it right.

## 1.2.0 - 29 Dec 2026

- **New:** the Journeys tab shows where each train ran from and to, and the points you earned on it.

## 1.1.0 - 29 Dec 2026

- **New:** a Mac version.

## 1.0.0 - 29 Dec 2026

- The first release, as a single exe that updates itself.
