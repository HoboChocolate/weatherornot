# Running it by itself

Three ways, and they stack. What you want depends on how much you need to
trust it.

## 1. Autostart the app at login

```bash
./install.sh --autostart
```

Drops a `.desktop` file in `~/.config/autostart/`, so the window opens when
you log in. Simple, and enough if the laptop stays logged in.

## 2. The alarm daemon (survives logout)

```bash
./install.sh --daemon
sudo loginctl enable-linger "$USER"     # only if you want it to outlive logout
```

Installs a **systemd user service** running `weatherornot.py --daemon`:
no window, just the forecast check and the alarm.

This exists because a windowed app dies with the X session. Log out, and the
alarm you set goes with it. The daemon doesn't - with lingering on, it keeps
running whether or not anyone is logged in.

The daemon and the app share one settings file and watch it for changes, so
you can set alarms in the window and the daemon picks them up within a
second. No restart, no duplicate alarms: whichever is running rings.

```bash
systemctl --user status weatherornot      # is it alive
journalctl --user -u weatherornot -f      # watch it work
systemctl --user restart weatherornot     # after an update
./install.sh --uninstall                  # take it all back out
```

Both at once is the usual choice:

```bash
./install.sh
```

## 3. Let the laptop wake itself up

The real weakness of a laptop alarm clock isn't software, it's a closed lid.
A suspended machine runs nothing, so nothing checks the forecast and nothing
rings.

`rtcwake` sets the hardware clock to wake the machine:

```bash
# wake at 3:30am tomorrow so the forecast check actually happens
sudo rtcwake -m no -l -t "$(date -d 'tomorrow 03:30' +%s)"
```

`-m no` means "don't suspend now, just arm the wake-up". Run it before you
shut the lid, and the machine comes back on its own in time to look at the
weather and ring.

To do it every night, add a line to your own crontab (`crontab -e`):

```
0 22 * * * /usr/bin/sudo /usr/sbin/rtcwake -m no -l -t $(date -d 'tomorrow 03:30' +\%s)
```

That needs a sudoers rule for `rtcwake` to run unprompted, so it is a
deliberate step rather than something `install.sh` does behind your back.

If the machine was asleep through an alarm, the app and the daemon both
notice the gap when they come back and will still ring inside the
45-minute grace period - after that they keep quiet and let the normal
alarm do its job, because an alarm shouting an hour late is worse than
none.

## What the daemon can't do

- **No snooze.** There's no window to tap, so it rings for three minutes
  and stops.
- **Audio needs a sound server.** With lingering on and nobody logged in,
  PulseAudio or PipeWire may not be running, and then the daemon has
  nothing to play through. It still logs every decision, so you can tell
  what it would have done. If you need noise with nobody logged in, that's
  a job for a wired-in buzzer, not Python.
