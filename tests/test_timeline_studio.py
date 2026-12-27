import copy
import pytest

import timeline_studio


def sample():
    return {"scenes":[{"duration":5,"captions":[{"start":1,"end":3,"text":"হ্যালো"}],"sounds":[{"at":2,"duration":1,"name":"pop"}]}]}


def test_drag_gesture_moves_clip_and_preserves_source():
    source=sample()
    changed=timeline_studio.apply_clip_gesture(source,"scene:0:caption:0",2,4)
    assert changed["scenes"][0]["captions"][0]["start"]==2
    assert source["scenes"][0]["captions"][0]["start"]==1


def test_track_lock_and_mute_state_are_independent():
    state=timeline_studio.set_track_state({}, "SFX", locked=True, muted=True)
    assert state["SFX"]=={"locked":True,"muted":True}
    changed=timeline_studio.set_track_state(state,"SFX",locked=False)
    assert changed["SFX"]=={"locked":False,"muted":True}


def test_unknown_track_state_is_rejected():
    with pytest.raises(ValueError):
        timeline_studio.set_track_state({}, "Unknown", muted=True)


def test_zoom_is_bounded_and_keeps_scroll_nonnegative():
    view=timeline_studio.zoom_viewport({"pixels_per_second":48,"scroll_x":20},2,30)
    assert view["pixels_per_second"]==96
    assert view["scroll_x"]==20
    assert timeline_studio.zoom_viewport(view,100,30)["pixels_per_second"]==240


def test_undo_redo_round_trip():
    before=sample()
    after=copy.deepcopy(before)
    after["scenes"][0]["captions"][0]["text"]="পরিবর্তিত"
    history=timeline_studio.history_push({"past":[],"future":[]},before)
    restored,history=timeline_studio.history_undo(history,after)
    assert restored==before
    forward,history=timeline_studio.history_redo(history,restored)
    assert forward==after


def test_new_edit_clears_redo_history():
    history={"past":[sample()],"future":[sample()]}
    changed=timeline_studio.history_push(history,sample())
    assert changed["future"]==[]
