"""GO+-compatible per-book folder names and stable collision handling."""

from bookget import bookdir


def test_safe_name_matches_go_cross_platform_rules():
    assert bookdir.safe_name('卷一: 上', 'fallback') == '卷一_ 上'
    assert bookdir.safe_name('  a/b\\c|d?*<>  ', 'fallback') == 'a_b_c_d____'
    assert bookdir.safe_name('CON', 'fallback') == '_CON'
    assert bookdir.safe_name('lpt1.txt', 'fallback') == '_lpt1.txt'
    assert bookdir.safe_name('', 'fallback') == 'fallback'
    assert bookdir.safe_name('... ', 'fallback') == 'fallback'
    assert len(bookdir.safe_name('书' * 200, 'fallback')) == 120


def test_allocate_folder_persists_and_handles_collisions(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    root = tmp_path / "library"
    first = bookdir.allocate_folder(root, "erara:1", fallback="Testbuch: mit Struktur")
    assert first == root / "Testbuch_ mit Struktur"
    assert first.is_dir()
    # Same stable site+book key reuses its folder even if a later request tries another name.
    again = bookdir.allocate_folder(root, "erara:1", requested="另一个名字", fallback="Testbuch")
    assert again == first
    # A different book with the same title gets -02 rather than mixing files.
    second = bookdir.allocate_folder(root, "erara:2", fallback="Testbuch: mit Struktur")
    assert second.name == "Testbuch_ mit Struktur-02"
    assert bookdir.folders_path().is_file()
