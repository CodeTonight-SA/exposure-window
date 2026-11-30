# exposure-window

This extension adds the `exposure-window` skill
(`skills/exposure-window/SKILL.md`). Use it when the user asks how exposed they
are to automated attacks, wants a security posture check, or asks about patch
speed, containment, backups or the exposure window.

The skill is read-only. It never changes infrastructure, never probes hosts the
user does not run, never shows a secret, and records "I don't know" as unknown
rather than estimating. It is built on Andrew Baker's public advice; Andrew
Baker and Capitec have not reviewed or endorsed it.
