import click
import os
import json

def test_pass_config_decorator_basic(tmp_path, monkeypatch):
    from click.decorators import pass_config
    app_dir = tmp_path / "test_app"
    app_dir.mkdir()
    cfg_file = app_dir / "config.json"
    cfg_file.write_text(json.dumps({"setting": "value"}))
    monkeypatch.setattr("click.utils.get_app_dir", lambda name, force_posix=False: str(app_dir))
    
    @click.pass_context
    @click.pass_config
    def sample_cmd(ctx, config):
        return config

    assert sample_cmd() == {"setting": "value"}

def test_pass_config_export():
    assert hasattr(click, "pass_config")
    assert callable(click.pass_config)

def test_pass_config_missing_file(tmp_path, monkeypatch):
    from click.decorators import pass_config
    app_dir = tmp_path / "missing_app"
    app_dir.mkdir()
    monkeypatch.setattr("click.utils.get_app_dir", lambda name, force_posix=False: str(app_dir))

    @click.pass_context
    @click.pass_config
    def sample_cmd(ctx, config):
        return config

    assert sample_cmd() == {}

def test_pass_config_command_integration(tmp_path, monkeypatch):
    app_dir = tmp_path / "cli_app"
    app_dir.mkdir()
    cfg_file = app_dir / "config.json"
    cfg_file.write_text(json.dumps({"debug": True}))
    monkeypatch.setattr(
        "click.utils.get_app_dir", lambda name, force_posix=False: str(app_dir)
    )

    @click.command(name="cli_app")
    @click.pass_config
    def cli(config):
        click.echo(f"Debug: {config.get('debug')}")

    runner = click.testing.CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "Debug: True" in result.output
