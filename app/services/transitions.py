from .ffmpeg import VIDEO, AUDIO_CODEC


def compose(parts, timeline, music, length):
    """Composite in YAML order, using the first clip's dimensions."""
    args = ["-filter_complex_threads", "2"]
    for path, _ in parts:
        args.extend(["-threads", "1", "-i", str(path)])
    graph = [
        "[0:v]split[canvas][first]",
        f"[canvas]trim=end_frame=1,drawbox=c=black:t=fill,"
        f"tpad=stop_mode=clone:stop_duration={length},trim=duration={length}[base0]"
    ]
    for i, ((_, duration), (start, opts)) in enumerate(zip(parts, timeline)):
        if i:
            graph.append(f"[base{i}]split[main{i}][ref{i}]")
            graph.append(f"[{i}:v][ref{i}]scale=rw:rh[scaled{i}]")
        layer = f"[scaled{i}]" if i else "[first]"
        base = f"[main{i}]" if i else "[base0]"
        effects = ["setpts=PTS-STARTPTS", "format=yuva420p",
                   f"lut=a=val*{opts.get('set_opacity', 1)}"]
        if fade := opts.get("fadein"):
            effects.append(f"fade=t=in:st=0:d={fade}:alpha=1")
        if fade := opts.get("fadeout"):
            effects.append(f"fade=t=out:st={duration-fade}:d={fade}:alpha=1")
        effects.append(f"setpts=PTS-STARTPTS+{round(start*30)}")
        graph.append(f"{layer}settb=1/30,{','.join(effects)}[layer{i}]")
        graph.append(f"{base}[layer{i}]overlay=eof_action=pass:repeatlast=0[base{i+1}]")
    return [*args, *music, "-filter_complex", ";".join(graph),
            "-map", f"[base{len(parts)}]", "-map", f"{len(parts)}:a:0",
            "-af", "asetpts=PTS-STARTPTS,apad", "-ar", "48000", "-t", str(length),
            *VIDEO, *AUDIO_CODEC]
