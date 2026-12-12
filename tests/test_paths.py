import json
from pathlib import Path

from r7_collector import cli


def test_paths_do_not_follow_external_working_directory(tmp_path, monkeypatch):
    project = tmp_path / "project"
    outside = tmp_path / "outside"
    project.mkdir()
    outside.mkdir()
    (project / "config.json").write_text(json.dumps({"items_json":"input.json", "html_files":{"https://example.org/a":"page.html"}}))
    monkeypatch.setattr(cli, "ROOT", project)
    monkeypatch.chdir(outside)
    monkeypatch.setattr("sys.argv", ["main.py", "--limit", "1", "--delay", "0"])
    def offline_crawl(client, delivery, config, limit):
        assert config["items_json"] == str(project / "input.json")
        assert config["html_files"]["https://example.org/a"] == str(project / "page.html")
        assert delivery.folder == project / "output"
        delivery.add("fixture", {field:"test value" for field in delivery.required}, "https://example.org/a")
    monkeypatch.setattr(cli.adapter, "crawl", offline_crawl)
    assert cli.main() == 0
    assert (project / "output/report.json").exists()
    assert not (outside / "output").exists()


def test_default_configuration_is_bundled():
    config = Path(cli.__file__).with_name("default_config.json")
    assert isinstance(json.loads(config.read_text(encoding="utf-8")), dict)
