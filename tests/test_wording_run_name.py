"""The wording check lets the resort's run name "Ulen" stand in the map's run list, and nowhere else."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('check_wording', Path(__file__).resolve().parents[1] / 'scripts/check_wording.py')
check_wording = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_wording)


def test_the_run_name_is_masked_only_as_a_name_in_the_run_list():
    row = '<span class="map-list-name">Ulen</span>'
    assert 'Ulen' not in check_wording.mask_run_names(row)
    for elsewhere in ('<p>Lift passes from Ulen</p>', '<span class="map-list-note">Ulen</span>', '<h2>Ulen</h2>'):
        assert check_wording.mask_run_names(elsewhere) == elsewhere


def test_the_word_is_still_banned(client):
    assert 'ulen' in check_wording.BANNED
