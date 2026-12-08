# Switching QuantBot back on (P25, QT-37) — five lines for a future box

1. Only on his own words to switch on, quoted verbatim in the box. Dry run first, inside the cap:
   `.venv-qb2/Scripts/python -m qb2.tools.capped -- .venv-qb2/Scripts/python -m qb2.tools.switch_on` — it changes nothing; paste its output.
2. If the clock or the cap line is not OK, stop and report it; never work around it.
3. Apply with his words: `... -m qb2.tools.switch_on --apply --words "<his words>"` — it re-enables QB2-Recorder and QB2-StatusPush only (v1 stays off) and arms the dead-man switch.
4. HOLD-CASH stays set: no as-if buy-back until his own separate words, then `python -m qb2.tools.clear_pause --hold-cash --words "<his words>"`.
5. Prove it: `Get-ScheduledTask -TaskName "QB2-*","QuantBot-*" | Select TaskName,State` (two Ready, two Disabled), then read the next recorder log in logs/recorder/ for a "run finished exit=0" line and that no console window opened.
