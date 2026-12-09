#!/usr/bin/env python3
"""Add T2MI PIDs from overrides/satellites-t2mi.xml to src/satellites.xml.

satellites.xml is generated from the LyngSat satellite pages. Some T2MI PIDs
are only listed on the pages of the single transponders, so they get lost on
every update. This script puts them back. It only edits the transponder lines
it needs, so the rest of the file stays byte for byte the same.

Usage: apply_t2mi_overrides.py [--check] [satellites.xml] [overrides.xml]
	--check  do not write, exit 1 when satellites.xml is not up to date
"""
import re
import sys
from os.path import abspath, dirname, join
from xml.etree import ElementTree

ROOT = dirname(dirname(abspath(__file__)))
SATELLITES = join(ROOT, "src", "satellites.xml")
OVERRIDES = join(ROOT, "overrides", "satellites-t2mi.xml")
DEFAULT_PID = 4096
TOLERANCE = 2000  # Frequencies in satellites.xml are in kHz, so 2 MHz.

SAT = re.compile(r'<sat\s[^>]*\bposition="(-?\d+)"')
TRANSPONDER = re.compile(r"<transponder\s")
ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')


def attributes(line):
	return dict(ATTRIBUTE.findall(line))


def setAttribute(line, name, value, after=None):
	"""Set or add an attribute in a transponder line, keeping everything else unchanged."""
	if re.search(rf'\b{name}="[^"]*"', line):
		return re.sub(rf'\b{name}="[^"]*"', f'{name}="{value}"', line, count=1)
	if after:
		match = re.search(rf'\b{after}="[^"]*"', line)
		if match:
			return f'{line[:match.end()]} {name}="{value}"{line[match.end():]}'
	return re.sub(r"\s*/>", f' {name}="{value}" />', line, count=1)


def readOverrides(path):
	streams = []
	for element in ElementTree.parse(path).getroot().iter("stream"):
		get = element.attrib.get
		streams.append({
			"position": int(get("position")),
			"frequency": int(get("frequency")),
			"polarization": int(get("polarization")),
			"plp": int(get("t2mi_plp_id")),
			"pid": int(get("t2mi_pid", DEFAULT_PID)),
			"is_id": get("is_id")
		})
	return streams


def apply(lines, streams):
	"""Return the new lines and a list of messages for streams that could not be applied."""
	lines = list(lines)
	messages = []
	for stream in streams:
		position = None
		candidates = []  # (index, attributes) of transponders on this frequency and polarization.
		for index, line in enumerate(lines):
			sat = SAT.search(line)
			if sat:
				position = int(sat.group(1))
			elif position == stream["position"] and TRANSPONDER.search(line):
				values = attributes(line)
				if int(values.get("polarization", -1)) == stream["polarization"] and abs(int(values.get("frequency", 0)) - stream["frequency"]) <= TOLERANCE and stream.get("is_id") in (None, values.get("is_id")):
					candidates.append((index, values))
		name = f'{stream["position"]} {stream["frequency"]} pol {stream["polarization"]} plp {stream["plp"]} pid {stream["pid"]}'
		if not candidates:
			messages.append(f"no transponder found for {name}")
			continue
		samePlp = [(index, values) for index, values in candidates if values.get("t2mi_plp_id") == str(stream["plp"])]
		if any(int(values.get("t2mi_pid", DEFAULT_PID)) == stream["pid"] for index, values in samePlp):
			continue  # Already there.
		withoutPid = [(index, values) for index, values in samePlp if "t2mi_pid" not in values]
		# Keep one line without t2mi_pid when the same PLP is also listed on the default PID.
		if any(other["pid"] == DEFAULT_PID and other["plp"] == stream["plp"] and other["position"] == stream["position"] and other["polarization"] == stream["polarization"] and abs(other["frequency"] - stream["frequency"]) <= TOLERANCE and other.get("is_id") == stream.get("is_id") for other in streams):
			withoutPid = withoutPid[1:]
		if withoutPid and stream["pid"] != DEFAULT_PID:
			index = withoutPid[0][0]
			lines[index] = setAttribute(lines[index], "t2mi_pid", stream["pid"], after="t2mi_plp_id")
			continue
		# Add a copy of the transponder for this PLP and PID after the last candidate.
		index = candidates[-1][0]
		line = setAttribute(lines[index], "t2mi_plp_id", stream["plp"])
		line = re.sub(r'\s\bt2mi_pid="[^"]*"', "", line)
		if stream["pid"] != DEFAULT_PID:
			line = setAttribute(line, "t2mi_pid", stream["pid"], after="t2mi_plp_id")
		lines.insert(index + 1, line)
	return lines, messages


def main(argv):
	check = "--check" in argv
	paths = [arg for arg in argv if not arg.startswith("--")]
	satellites = paths[0] if paths else SATELLITES
	overrides = paths[1] if len(paths) > 1 else OVERRIDES
	with open(satellites, encoding="utf-8", newline="") as file:
		lines = file.read().splitlines(keepends=True)
	newLines, messages = apply(lines, readOverrides(overrides))
	for message in messages:
		print(f"WARNING: {message}", file=sys.stderr)
	if newLines == lines:
		print("satellites.xml is up to date.")
		return 0
	if check:
		print("satellites.xml is missing T2MI overrides, run tools/apply_t2mi_overrides.py.", file=sys.stderr)
		return 1
	with open(satellites, "w", encoding="utf-8", newline="") as file:
		file.write("".join(newLines))
	added = len(newLines) - len(lines)
	print(f"satellites.xml updated ({sum(1 for line in newLines if line not in lines) - added} line(s) changed, {added} added).")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
