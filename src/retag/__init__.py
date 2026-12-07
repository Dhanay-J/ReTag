import argparse
from pathlib import Path
from guessit import guessit
import re
import subprocess

SUPPORTED_FORMATS = ['.mp4', '.mkv', 'avi']
FILENAME_PREFIX_NOISE_RE = re.compile(r"^@[a-z0-9]+[.-_ ]", re.I)

def rename(file: Path, output_filename: str, dry: bool = False):
    if output_filename.strip():
        target_path = file.with_stem(output_filename)
        if dry:
            print(f'[DRY] Would rename: {file.stem} -> {output_filename}')
            return
        file.rename(target_path)
        print(f'Renamed:{file.stem} -> {output_filename}')


def change_title_metadata(video_path: Path, new_title="", dry: bool = False) -> bool:
    """
    Change title metadata from a single video file.
    
    Args:
        video_path: Path to the video file
        dry: Dry run without actual change
        
    Returns:
        True if successful, False otherwise
    """
    
    if not video_path.exists():
        print(f"File not found: {video_path}")
        return False

    if dry:
        print(f"[DRY] Would set title: {new_title}")
        return True

    
    # Create a temporary output file
    temp_path = video_path.with_suffix('.tmp' + video_path.suffix)
    
    try:
        # Use ffmpeg to copy all streams but remove title metadata
        cmd = [
            'ffmpeg',
            '-i', str(video_path),
            '-map', '0',
            '-c', 'copy',
            '-metadata', f'title={new_title}',  # Set title
            '-y',  # Overwrite without asking
            str(temp_path)
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        if result.returncode == 0:
            # Replace original file with processed file
            temp_path.replace(video_path)
            print(f"Set Title: {new_title}")
            return True
        else:
            print(f"✗ Failed to process: {video_path.name}")
            print(f"Error: {result.stderr}")
            # Clean up temp file if it exists
            if temp_path.exists():
                temp_path.unlink()
            return False
            
    except subprocess.TimeoutExpired:
        print(f"✗ Timeout processing: {video_path.name}")
        if temp_path.exists():
            temp_path.unlink()
        return False
    except Exception as e:
        print(f"✗ Error processing {video_path.name}: {e}")
        if temp_path.exists():
            temp_path.unlink()
        return False

    
def process(paths: list[Path], dry: bool = False):
    for path in paths:
        if not (path.is_file() and path.suffix in SUPPORTED_FORMATS):
            continue

        src = guessit(path.stem)

        if src.get("type") == "episode" and all(
            k in src for k in ("title", "season", "episode", "screen_size")
        ):
            src['title'] = FILENAME_PREFIX_NOISE_RE.sub("", src['title'])
            normalized_name = (
                f"{src['title']} S{src['season']:02}E{src['episode']:02} {src['screen_size']}"
            )
            # Order matters
            change_title_metadata(path, normalized_name, dry=dry)
            rename(path, normalized_name, dry=dry)

        
def main() -> None:
    ap = argparse.ArgumentParser(description="Metadata fixer")
    ap.add_argument('input', help='Input folder or file')
    ap.add_argument('-d', '--dry', help='Dry run without actual change', action='store_true')
    args = ap.parse_args()

    src = Path(args.input)
    dry = bool(args.dry)  # normalize in case of 0/1/True/False

    if(not src.exists()):
        print("Invalid src", src)
        return

    
    if src.is_file():
        print(src)
        process([src], dry=dry)
    else:
        ls_folder = [d for d in src.iterdir() if d.is_file()]
        process(ls_folder, dry=dry)