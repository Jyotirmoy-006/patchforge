import click
import asyncio
import pytest

def test_async_command_execution():
    @click.command()
    @click.async_command
    async def run(): return "done"
    assert asyncio.run(run.callback()) == "done"

def test_async_command_with_args():
    @click.async_command
    async def run(val):
        await asyncio.sleep(0.01)
        return val
    assert asyncio.run(run.callback("test")) == "test"

def test_async_command_decorator_name():
    from click import async_command
    assert async_command.__name__ == "async_command"

def test_async_command_is_callable():
    import click
    assert callable(click.async_command)