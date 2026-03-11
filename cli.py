"""CLI for the Science Education Video Pipeline."""

import argparse
import json
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown

console = Console()


def cmd_new(args):
    """Create a new video project with a generated script."""
    from pipeline.script_generator import generate_script
    from pipeline.project import create_project, save_script, generate_capcut_notes

    console.print(f"\n[bold blue]Generating script:[/] {args.topic}")
    console.print(f"[dim]Grade level: {args.grade} | Max: {args.max_duration} min[/]\n")

    with console.status("Claude is writing your script..."):
        script = generate_script(args.topic, args.grade, args.max_duration)

    # Create project and save
    project_dir = create_project(args.topic)
    json_path, md_path = save_script(script, project_dir)
    capcut_path = generate_capcut_notes(script, project_dir)

    # Display the script
    console.print(Panel(f"[bold]{script.title}[/bold]\n{script.summary}",
                        title="Generated Script", border_style="green"))

    table = Table(title="Segments", show_lines=True)
    table.add_column("#", style="bold", width=4)
    table.add_column("Title", style="cyan", width=25)
    table.add_column("Duration", width=10)
    table.add_column("Key Terms", style="yellow", width=30)

    for seg in script.segments:
        mins = int(seg.duration_estimate_sec) // 60
        secs = int(seg.duration_estimate_sec) % 60
        table.add_row(
            str(seg.index),
            seg.title,
            f"{mins}:{secs:02d}",
            ", ".join(seg.key_terms),
        )

    console.print(table)

    total_min = int(script.total_duration_estimate_sec) // 60
    total_sec = int(script.total_duration_estimate_sec) % 60
    console.print(f"\n[bold green]Total duration:[/] {total_min}:{total_sec:02d}")
    console.print(f"[dim]Project: {project_dir}[/]")
    console.print(f"[dim]Script:  {md_path}[/]")
    console.print(f"[dim]CapCut:  {capcut_path}[/]\n")


def cmd_audio(args):
    """Generate TTS audio for a project."""
    from pipeline.project import find_project, load_script, save_script
    from pipeline.tts import generate_all_audio
    from pipeline.config import get_voice_config

    project_dir = find_project(args.project)
    script = load_script(project_dir)
    voice_config = get_voice_config(args.voice)

    console.print(f"\n[bold blue]Generating audio for:[/] {script.title}")
    console.print(f"[dim]Voice: {voice_config.voice_id} | Segments: {len(script.segments)}[/]\n")

    script = generate_all_audio(script, voice_config, project_dir / "audio")

    # Save updated script with audio paths
    save_script(script, project_dir)
    console.print(f"\n[bold green]Audio generation complete![/]")
    console.print(f"[dim]Files saved to: {project_dir / 'audio'}[/]\n")


def cmd_visuals(args):
    """Generate whiteboard visuals for a project."""
    from pipeline.project import find_project, load_script, save_script
    from pipeline.visuals import generate_all_visuals, generate_storyboard, DalleGenerator
    from pipeline.kie_ai import KieAIGenerator
    from pipeline.config import get_config

    project_dir = find_project(args.project)
    script = load_script(project_dir)
    cfg = get_config()
    style_config = cfg.visual_style.get("whiteboard", {})

    generator = None
    if args.engine == "kie":
        console.print(f"\n[bold blue]Generating Kie AI (Nano Banana) whiteboard visuals for:[/] {script.title}")
        console.print(f"[dim]{len(script.segments)} images via Nano Banana 2 (~$0.04 each)[/]\n")
        generator = KieAIGenerator(
            api_key=cfg.kie_ai.api_key,
            model=cfg.kie_ai.model,
            aspect_ratio=cfg.kie_ai.aspect_ratio,
            resolution=cfg.kie_ai.resolution,
        )
    elif args.engine == "dalle":
        console.print(f"\n[bold blue]Generating DALL-E whiteboard visuals for:[/] {script.title}")
        console.print(f"[dim]{len(script.segments)} images (~$0.04-0.08 each)[/]\n")
        generator = DalleGenerator(
            api_key=cfg.openai.api_key,
            model=cfg.openai.dalle_model,
            size=cfg.openai.image_size,
            quality=cfg.openai.quality,
        )
    else:
        console.print(f"\n[bold blue]Generating placeholder visuals for:[/] {script.title}\n")

    script = generate_all_visuals(script, project_dir / "visuals", generator=generator, style_config=style_config)
    storyboard = generate_storyboard(script, project_dir / "visuals")

    save_script(script, project_dir)
    console.print(f"\n[bold green]Visuals complete![/]")
    console.print(f"[dim]Storyboard: {storyboard}[/]\n")


def cmd_build(args):
    """Run the full pipeline: script -> audio -> visuals."""
    from pipeline.script_generator import generate_script
    from pipeline.project import create_project, save_script, generate_capcut_notes, export_visual_instructions
    from pipeline.tts import generate_all_audio
    from pipeline.visuals import generate_all_visuals, generate_storyboard
    from pipeline.thumbnail import generate_thumbnail
    from pipeline.kie_ai import KieAIGenerator
    from pipeline.capcut_draft import assemble_draft
    from pipeline.config import get_voice_config, get_config

    console.print(Panel(
        f"[bold]Topic:[/] {args.topic}\n[bold]Grade:[/] {args.grade}\n[bold]Max:[/] {args.max_duration} min",
        title="Full Build", border_style="blue",
    ))

    # Step 1: Script
    console.print("\n[bold cyan]Step 1/5:[/] Generating script...")
    with console.status("Claude is writing your script..."):
        script = generate_script(args.topic, args.grade, args.max_duration)
    project_dir = create_project(args.topic)
    save_script(script, project_dir)
    console.print(f"  [green]Script ready: {script.title}[/]")

    # Step 2: Audio
    console.print("\n[bold cyan]Step 2/5:[/] Generating audio...")
    voice_config = get_voice_config(args.voice)
    script = generate_all_audio(script, voice_config, project_dir / "audio")
    save_script(script, project_dir)

    # Step 3: Visuals
    console.print("\n[bold cyan]Step 3/5:[/] Generating Kie AI whiteboard visuals...")
    cfg = get_config()
    style_config = cfg.visual_style.get("whiteboard", {})
    generator = KieAIGenerator(
        api_key=cfg.kie_ai.api_key,
        model=cfg.kie_ai.model,
        aspect_ratio=cfg.kie_ai.aspect_ratio,
        resolution=cfg.kie_ai.resolution,
    )
    script = generate_all_visuals(script, project_dir / "visuals", generator=generator, style_config=style_config)
    generate_storyboard(script, project_dir / "visuals")
    save_script(script, project_dir)

    # Thumbnail
    console.print("\n[bold cyan]Step 4/5:[/] Generating thumbnail...")
    thumb_path = generate_thumbnail(script, project_dir, engine="dalle")
    console.print(f"  [green]Thumbnail: {thumb_path}[/]")

    # CapCut notes + visual instructions
    capcut_path = generate_capcut_notes(script, project_dir)
    instructions_dir = export_visual_instructions(script, project_dir)

    # Step 5: Assemble CapCut draft
    console.print("\n[bold cyan]Step 5/5:[/] Assembling CapCut draft...")
    try:
        draft_path = assemble_draft(script, project_dir)
        draft_msg = f"CapCut Draft: {draft_path}"
    except FileNotFoundError as e:
        draft_msg = f"CapCut Draft: Skipped ({e})"
        console.print(f"  [yellow]Warning: {e}[/]")

    console.print(Panel(
        f"[bold green]Build complete![/]\n\n"
        f"Project:      {project_dir}\n"
        f"Script:       {project_dir / 'script' / 'script.md'}\n"
        f"Audio:        {project_dir / 'audio'}\n"
        f"Visuals:      {project_dir / 'visuals'}\n"
        f"Thumbnail:    {thumb_path}\n"
        f"Instructions: {instructions_dir}\n"
        f"CapCut Notes: {capcut_path}\n"
        f"{draft_msg}",
        title="Done", border_style="green",
    ))


def cmd_assemble(args):
    """Assemble a CapCut draft from project assets."""
    from pipeline.project import find_project, load_script
    from pipeline.capcut_draft import assemble_draft

    project_dir = find_project(args.project)
    script = load_script(project_dir)

    console.print(f"\n[bold blue]Assembling CapCut draft:[/] {script.title}\n")

    draft_path = assemble_draft(script, project_dir)

    console.print(f"\n[bold green]CapCut draft created![/]")
    console.print(f"[dim]Draft: {draft_path}[/]")
    console.print(f"\nOpen CapCut and add transitions manually:")
    console.print(f"  Click between clips > Pick a transition > Apply to All\n")


def cmd_instructions(args):
    """Export visual instructions as individual text files."""
    from pipeline.project import find_project, load_script, export_visual_instructions

    project_dir = find_project(args.project)
    script = load_script(project_dir)

    instructions_dir = export_visual_instructions(script, project_dir)

    console.print(f"\n[bold green]Visual instructions exported![/]")
    console.print(f"[dim]Location: {instructions_dir}[/]\n")

    for seg in script.segments:
        desc_preview = seg.visual_description[:60].encode("ascii", "replace").decode()
        console.print(f"  [cyan]{seg.index:02d}[/] {seg.title} - {desc_preview}...")

    console.print(f"\n  [yellow]+ 00_all_instructions.txt[/] (combined reference)")
    console.print(f"\nOpen these files in your whiteboard app as drawing guides.\n")


def cmd_list(args):
    """List all projects."""
    from pipeline.project import list_projects

    projects = list_projects()
    if not projects:
        console.print("[dim]No projects yet. Run 'python cli.py new <topic>' to create one.[/]")
        return

    table = Table(title="Projects")
    table.add_column("Name", style="cyan")
    table.add_column("Script", width=8)
    table.add_column("Audio", width=8)
    table.add_column("Visuals", width=8)

    for p in projects:
        table.add_row(
            p["name"],
            "[green]yes[/]" if p["has_script"] else "[red]no[/]",
            str(p["audio_files"]),
            str(p["visual_files"]),
        )

    console.print(table)


def cmd_voices(args):
    """List available ElevenLabs voices."""
    from pipeline.tts import list_voices

    console.print("\n[bold]Available ElevenLabs Voices:[/]\n")
    voices = list_voices()

    table = Table()
    table.add_column("Name", style="cyan")
    table.add_column("Voice ID", style="dim")
    table.add_column("Category")

    for v in voices:
        table.add_row(v["name"], v["voice_id"], v["category"])

    console.print(table)


def cmd_thumbnail(args):
    """Generate a YouTube thumbnail for a project."""
    from pipeline.project import find_project, load_script
    from pipeline.thumbnail import generate_thumbnail

    project_dir = find_project(args.project)
    script = load_script(project_dir)

    engine = getattr(args, "engine", "dalle")
    console.print(f"\n[bold blue]Generating thumbnail for:[/] {script.title}")
    console.print(f"[dim]Engine: {engine}[/]\n")
    thumb_path = generate_thumbnail(script, project_dir, engine=engine)
    console.print(f"\n[bold green]Thumbnail created![/]")
    console.print(f"[dim]{thumb_path}[/]\n")


def cmd_regen(args):
    """Regenerate a single segment with feedback."""
    from pipeline.project import find_project, load_script, save_script
    from pipeline.script_generator import regenerate_segment

    project_dir = find_project(args.project)
    script = load_script(project_dir)

    console.print(f"\n[bold blue]Regenerating segment {args.segment}:[/] {args.feedback}\n")

    with console.status("Claude is rewriting the segment..."):
        script = regenerate_segment(script, args.segment, args.feedback)

    save_script(script, project_dir)

    # Show the updated segment
    for seg in script.segments:
        if seg.index == args.segment:
            console.print(Panel(
                f"[bold]{seg.title}[/]\n\n{seg.narration}\n\n"
                f"[dim]Visual: {seg.visual_description}[/]",
                title=f"Segment {seg.index} (Updated)",
                border_style="green",
            ))
            break

    console.print(f"[dim]Script updated at: {project_dir / 'script'}[/]\n")


def main():
    parser = argparse.ArgumentParser(
        description="Science Education Video Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               "  python cli.py new \"Photosynthesis\" --grade elementary\n"
               "  python cli.py build \"How volcanoes work\" --grade middle\n"
               "  python cli.py audio my_project\n"
               "  python cli.py regen my_project 3 \"make it simpler\"\n",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # new
    p_new = subparsers.add_parser("new", help="Generate a script for a new topic")
    p_new.add_argument("topic", help="The science topic to create a video about")
    p_new.add_argument("--grade", default="elementary",
                       choices=["elementary", "middle", "high", "college"])
    p_new.add_argument("--max-duration", type=int, default=20, help="Max video length in minutes")
    p_new.set_defaults(func=cmd_new)

    # audio
    p_audio = subparsers.add_parser("audio", help="Generate TTS audio for a project")
    p_audio.add_argument("project", help="Project name (partial match OK)")
    p_audio.add_argument("--voice", default=None, help="ElevenLabs voice ID override")
    p_audio.set_defaults(func=cmd_audio)

    # visuals
    p_vis = subparsers.add_parser("visuals", help="Generate whiteboard visuals")
    p_vis.add_argument("project", help="Project name")
    p_vis.add_argument("--engine", default="kie", choices=["kie", "dalle", "placeholder"],
                       help="Image generation engine (default: kie)")
    p_vis.set_defaults(func=cmd_visuals)

    # build
    p_build = subparsers.add_parser("build", help="Full pipeline: script + audio + visuals")
    p_build.add_argument("topic", help="The science topic")
    p_build.add_argument("--grade", default="elementary",
                         choices=["elementary", "middle", "high", "college"])
    p_build.add_argument("--max-duration", type=int, default=20)
    p_build.add_argument("--voice", default=None, help="ElevenLabs voice ID override")
    p_build.set_defaults(func=cmd_build)

    # assemble
    p_asm = subparsers.add_parser("assemble", help="Assemble a CapCut draft from project assets")
    p_asm.add_argument("project", help="Project name")
    p_asm.set_defaults(func=cmd_assemble)

    # instructions
    p_inst = subparsers.add_parser("instructions", help="Export visual instructions as text files")
    p_inst.add_argument("project", help="Project name")
    p_inst.set_defaults(func=cmd_instructions)

    # list
    p_list = subparsers.add_parser("list", help="List all projects")
    p_list.set_defaults(func=cmd_list)

    # voices
    p_voices = subparsers.add_parser("voices", help="List available ElevenLabs voices")
    p_voices.set_defaults(func=cmd_voices)

    # thumbnail
    p_thumb = subparsers.add_parser("thumbnail", help="Generate a YouTube thumbnail")
    p_thumb.add_argument("project", help="Project name")
    p_thumb.add_argument("--engine", default="dalle", choices=["dalle", "kie", "placeholder"],
                         help="Image generation engine (default: dalle)")
    p_thumb.set_defaults(func=cmd_thumbnail)

    # regen
    p_regen = subparsers.add_parser("regen", help="Regenerate a segment with feedback")
    p_regen.add_argument("project", help="Project name")
    p_regen.add_argument("segment", type=int, help="Segment index to regenerate")
    p_regen.add_argument("feedback", help="What to change about the segment")
    p_regen.set_defaults(func=cmd_regen)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        args.func(args)
    except Exception as e:
        console.print(f"\n[bold red]Error:[/] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
