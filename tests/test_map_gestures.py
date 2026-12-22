"""The 3D map answers to the same moves as Google Maps (16 Dec 2026). The moves themselves are driven in a real
browser by the run ledger's mapgestures.mjs; here only what the page says about them is held in place."""


def test_map_says_how_it_moves_in_googles_terms(client):
    page = client.get('/map').get_data(as_text=True)
    assert 'Drag to move it, pinch to zoom, twist two fingers to turn it, slide two fingers up or down to tilt it' in page
    assert 'Drag sideways to turn it' not in page


def test_map_script_carries_a_new_version_so_phones_fetch_the_new_moves(client):
    page = client.get('/map').get_data(as_text=True)
    assert 'js/mountain-map.js?v=map-17' in page


def test_map_has_a_tip_about_turning_that_starts_hidden(client):
    page = client.get('/map').get_data(as_text=True)
    assert '<p id="map-tip" class="map-tip" role="status" hidden></p>' in page
    assert 'tap twice, hold and drag to turn it' in page
