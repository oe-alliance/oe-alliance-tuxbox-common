import subprocess
import sys
from os.path import abspath, dirname, join

ROOT = dirname(dirname(abspath(__file__)))
sys.path.insert(0, join(ROOT, "tools"))

import apply_t2mi_overrides as t2mi  # noqa: E402

SATELLITES = """<?xml version="1.0" encoding="UTF-8"?>
<satellites>
	<sat name="16.0E Eutelsat 16A" flags="1" position="160">
		<transponder frequency="11402000" symbol_rate="17500000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="0" />
		<transponder frequency="11429000" symbol_rate="28330000" polarization="1" fec_inner="7" system="1" modulation="2" />
	</sat>
	<sat name="53.0E Express AM6" flags="1" position="530">
		<transponder frequency="10909000" symbol_rate="28724000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="1" />
		<transponder frequency="10936000" symbol_rate="5120000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="1" />
	</sat>
	<sat name="160.0W Test" flags="1" position="-1600">
		<transponder frequency="11402000" symbol_rate="17500000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="0" />
	</sat>
</satellites>
"""


def stream(position, frequency, polarization, plp, pid):
	return {"position": position, "frequency": frequency, "polarization": polarization, "plp": plp, "pid": pid}


def run(streams):
	lines = SATELLITES.splitlines(keepends=True)
	newLines, messages = t2mi.apply(lines, streams)
	return lines, newLines, messages


def changed(old, new):
	return [line.strip() for line in new if line not in old]


def test_adds_pid_to_existing_plp():
	old, new, messages = run([stream(160, 11402000, 1, 0, 4095)])
	assert messages == []
	assert changed(old, new) == ['<transponder frequency="11402000" symbol_rate="17500000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="0" t2mi_pid="4095" />']
	assert len(new) == len(old)


def test_only_the_matching_position_changes():
	old, new, messages = run([stream(160, 11402000, 1, 0, 4095)])
	assert sum(1 for a, b in zip(old, new) if a != b) == 1
	assert 'position="-1600"' in "".join(new) and new[-3] == old[-3]  # Same frequency on another satellite is untouched.


def test_frequency_tolerance():
	old, new, messages = run([stream(160, 11403500, 1, 0, 4095)])
	assert messages == [] and 't2mi_pid="4095"' in "".join(new)
	old, new, messages = run([stream(160, 11405000, 1, 0, 4095)])
	assert new == old and messages


def test_second_pid_adds_a_copy_for_the_new_plp():
	old, new, messages = run([stream(530, 10909000, 1, 2, 4097)])
	assert messages == []
	added = changed(old, new)
	assert added == ['<transponder frequency="10909000" symbol_rate="28724000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="2" t2mi_pid="4097" />']
	assert new.index(next(line for line in new if 't2mi_plp_id="2"' in line)) == old.index(next(line for line in old if 'frequency="10909000"' in line)) + 1


def test_default_pid_is_not_written():
	old, new, messages = run([stream(530, 10909000, 1, 3, 4096)])
	assert changed(old, new) == ['<transponder frequency="10909000" symbol_rate="28724000" polarization="1" fec_inner="3" system="1" modulation="2" t2mi_plp_id="3" />']
	old, new, messages = run([stream(530, 10909000, 1, 1, 4096)])
	assert new == old  # PLP 1 without t2mi_pid already uses 4096.


def test_same_plp_with_two_pids():
	old, new, messages = run([stream(160, 11402000, 1, 0, 4095), stream(160, 11402000, 1, 0, 4097)])
	text = "".join(new)
	assert 't2mi_plp_id="0" t2mi_pid="4095"' in text and 't2mi_plp_id="0" t2mi_pid="4097"' in text
	assert len(new) == len(old) + 1


def test_running_twice_changes_nothing():
	streams = [stream(160, 11402000, 1, 0, 4095), stream(530, 10909000, 1, 2, 4097), stream(530, 10909000, 1, 2, 4100)]
	old, new, messages = run(streams)
	again, messages = t2mi.apply(new, streams)
	assert again == new


def test_unknown_transponder_is_reported():
	old, new, messages = run([stream(192, 11402000, 1, 0, 4095)])
	assert new == old
	assert messages == ["no transponder found for 192 11402000 pol 1 plp 0 pid 4095"]


def test_repository_files_are_in_sync():
	"""src/satellites.xml must contain every entry of overrides/satellites-t2mi.xml."""
	result = subprocess.run([sys.executable, join(ROOT, "tools", "apply_t2mi_overrides.py"), "--check"], capture_output=True, text=True)
	assert result.returncode == 0, result.stderr
	assert "WARNING" not in result.stderr, result.stderr


MIS = """<?xml version="1.0" encoding="UTF-8"?>
<satellites>
	<sat name="3.0E Eutelsat 3B" flags="1" position="31">
		<transponder frequency="4063000" symbol_rate="5000000" polarization="2" fec_inner="2" system="1" modulation="1" is_id="1" t2mi_plp_id="1" />
		<transponder frequency="4063000" symbol_rate="5000000" polarization="2" fec_inner="2" system="1" modulation="1" is_id="4" t2mi_plp_id="0" />
		<transponder frequency="4063000" symbol_rate="5000000" polarization="2" fec_inner="2" system="1" modulation="1" is_id="5" t2mi_plp_id="0" />
	</sat>
</satellites>
"""


def test_is_id_selects_the_stream():
	lines = MIS.splitlines(keepends=True)
	streams = [dict(stream(31, 4063000, 2, 0, 4100), is_id="5"), dict(stream(31, 4063000, 2, 0, 4098), is_id="4")]
	new, messages = t2mi.apply(lines, streams)
	text = "".join(new)
	assert messages == [] and len(new) == len(lines)
	assert 'is_id="4" t2mi_plp_id="0" t2mi_pid="4098"' in text and 'is_id="5" t2mi_plp_id="0" t2mi_pid="4100"' in text
	assert 'is_id="1" t2mi_plp_id="1" />' in text


def test_default_pid_keeps_one_line():
	"""PLP 0 sent on 4096 and on 4097: the existing line stays 4096, a copy gets 4097."""
	old, new, messages = run([stream(160, 11402000, 1, 0, 4096), stream(160, 11402000, 1, 0, 4097)])
	text = "".join(new)
	assert 't2mi_plp_id="0" />' in text and 't2mi_plp_id="0" t2mi_pid="4097" />' in text
	assert len(new) == len(old) + 1
