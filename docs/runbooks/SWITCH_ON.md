# Switching QuantBot back on (P25, QT-37; one run a day since P26, QT-38) — for a future box

1. Only on his own words to switch on, quoted verbatim in the box. Dry run first, inside the cap:
   `.venv-qb2/Scripts/python -m qb2.tools.capped -- .venv-qb2/Scripts/python -m qb2.tools.switch_on` — it changes nothing; paste its output.
2. If the clock or the cap line is not OK, stop and report it; never work around it.
3. Apply with his words: `... -m qb2.tools.switch_on --apply --words "<his words>"` — it re-enables QB2-Recorder ONLY (the one daily run, `qb2.tools.daily_run`, 10:20 UK on weekdays or when the PC is next turned on) and arms the dead-man switch. QB2-StatusPush and v1's two tasks stay Disabled: the push is the daily run's last step.
4. HOLD-CASH stays set: no paper buy-back until his own separate words, then `python -m qb2.tools.clear_pause --hold-cash --words "<his words>"`. After a switch-off or a dead-man exit the next daily run then issues the paper buy, filled at the next London open (`qb2/advisor/buy_back.py`); after an urgent exit only the 10% rule buys back.
5. Prove it: `Get-ScheduledTask -TaskName "QB2-*","QuantBot-*" | Select TaskName,State` (one Ready, three Disabled), then read the next log in logs/recorder/ for "advisor step: completed" and a "run finished" line, and check that no console window opened.
