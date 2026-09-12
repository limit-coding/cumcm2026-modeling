"""Copy verified skills. Existing installations are skipped unless explicitly replaced."""
from pathlib import Path
import argparse, datetime, shutil, sys
from verify_bundle import verify

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination',type=Path,default=Path.home()/'.codex'/'skills')
    parser.add_argument('--include-runtime',action='store_true')
    parser.add_argument('--overwrite',action='store_true')
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    manifest=verify(root)
    destination=args.destination.expanduser().resolve()
    if destination==root or destination.is_relative_to(root):
        parser.error('Destination must be outside this bundle.')
    stamp=datetime.datetime.now().strftime('%Y%m%dT%H%M%S%f')
    installed=skipped=0
    for skill in manifest['skills']:
        if skill['group']=='runtime-skills' and not args.include_runtime: continue
        source=(root/skill['path']).resolve()
        target=destination/skill['name']
        if target.exists() or target.is_symlink():
            if not args.overwrite:
                print('SKIP existing '+skill['name']);skipped+=1;continue
            if target.is_symlink() or not target.resolve().is_relative_to(destination):
                parser.error('Refusing to replace a symlink or escaped destination.')
            backup=destination.parent/(destination.name+'-backups')/stamp/skill['name']
            print('BACKUP '+str(backup))
            if not args.dry_run:
                backup.parent.mkdir(parents=True,exist_ok=True)
                shutil.move(str(target),str(backup))
        print(('WOULD INSTALL ' if args.dry_run else 'INSTALL ')+skill['name'])
        if not args.dry_run:
            destination.mkdir(parents=True,exist_ok=True)
            shutil.copytree(source,target,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        installed+=1
    print(f"{'Planned' if args.dry_run else 'Installed'} {installed}; skipped {skipped}.")

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError) as exc:
        print(str(exc),file=sys.stderr);sys.exit(1)
