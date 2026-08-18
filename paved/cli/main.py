from __future__ import annotations

import json
from pathlib import Path

import click
import yaml

from paved.admission.policies import AdmissionError
from paved.bootstrap import Platform


def _default_data_dir() -> Path:
    return Path.cwd() / "data"


def _load_platform(data_dir: Path | None) -> Platform:
    root = data_dir or _default_data_dir()
    return Platform(root)


@click.group()
@click.option("--data-dir", type=click.Path(path_type=Path), default=None, help="Platform data directory")
@click.pass_context
def cli(ctx: click.Context, data_dir: Path | None) -> None:
    ctx.ensure_object(dict)
    ctx.obj["platform"] = _load_platform(data_dir)


@cli.command()
@click.option("-f", "--file", "files", multiple=True, type=click.Path(exists=True, path_type=Path), required=True)
@click.pass_context
def apply(ctx: click.Context, files: tuple[Path, ...]) -> None:
    """Apply a resource manifest (Layer A on-ramp)."""
    platform: Platform = ctx.obj["platform"]
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        try:
            resource = platform.apply(data)
            click.echo(f"{resource.kind}/{resource.metadata.name} applied")
        except AdmissionError as exc:
            raise click.ClickException(str(exc)) from exc


@cli.command()
@click.argument("kind")
@click.argument("name")
@click.option("--namespace", default="default")
@click.pass_context
def get(ctx: click.Context, kind: str, name: str, namespace: str) -> None:
    """Get a resource."""
    platform: Platform = ctx.obj["platform"]
    resource = platform.get(kind, name, namespace)
    if resource is None:
        raise click.ClickException(f"{kind}/{name} not found")
    click.echo(yaml.dump(resource.to_dict(), default_flow_style=False))


@cli.command("list")
@click.argument("kind", required=False)
@click.pass_context
def list_resources(ctx: click.Context, kind: str | None) -> None:
    """List resources."""
    platform: Platform = ctx.obj["platform"]
    resources = platform.list(kind)
    if not resources:
        click.echo("No resources found.")
        return
    for resource in resources:
        phase = resource.status.get("phase", "-")
        click.echo(f"{resource.kind}/{resource.metadata.namespace}/{resource.metadata.name}\t{phase}")


@cli.command()
@click.argument("kind")
@click.argument("name")
@click.option("--namespace", default="default")
@click.pass_context
def delete(ctx: click.Context, kind: str, name: str, namespace: str) -> None:
    """Delete a resource."""
    platform: Platform = ctx.obj["platform"]
    resource = platform.delete(kind, name, namespace)
    if resource is None:
        click.echo(f"{kind}/{name} deleted")
    else:
        click.echo(f"{kind}/{name} marked for deletion (finalizers pending)")


@cli.command()
@click.argument("kind")
@click.pass_context
def explain(ctx: click.Context, kind: str) -> None:
    """Explain a resource type schema (Layer P)."""
    platform: Platform = ctx.obj["platform"]
    definition = None
    for d in platform.registry.list_definitions():
        if d.kind.lower() == kind.lower():
            definition = d
            break
    if definition is None:
        raise click.ClickException(f"unknown kind: {kind}")
    click.echo(definition.explain())


@cli.group()
def catalog() -> None:
    """Catalog commands (Layer D)."""


@catalog.command("list")
@click.pass_context
def catalog_list(ctx: click.Context) -> None:
    platform: Platform = ctx.obj["platform"]
    click.echo("Capabilities:")
    for cap in platform.catalog.list_capabilities():
        click.echo(f"  {cap.name}\t{cap.title}\towner={cap.owner}\tlifecycle={cap.lifecycle}")
    click.echo("\nInstances:")
    for inst in platform.catalog.list_instances():
        click.echo(f"  {inst.capability}/{inst.name}\t{inst.url}\towner={inst.owner}")


@catalog.command("search")
@click.argument("query")
@click.pass_context
def catalog_search(ctx: click.Context, query: str) -> None:
    platform: Platform = ctx.obj["platform"]
    results = platform.catalog.search(query)
    if not results:
        click.echo("No capabilities matched.")
        return
    for cap in results:
        click.echo(f"{cap.name}: {cap.title} — {cap.description}")


if __name__ == "__main__":
    cli()
