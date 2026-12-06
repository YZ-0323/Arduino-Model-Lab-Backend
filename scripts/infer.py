import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from circuitlab.inference import DEFAULT_ADAPTER, Generator


def main():
    parser = argparse.ArgumentParser(description='Generate text with the bundled Arduino adapter.')
    parser.add_argument('--model', default='Qwen/Qwen2.5-Coder-1.5B-Instruct')
    parser.add_argument('--adapter', default=DEFAULT_ADAPTER)
    parser.add_argument('--prompt', required=True)
    parser.add_argument('--out', help='Save the raw response as UTF-8 text')
    parser.add_argument('--cpu', action='store_true')
    parser.add_argument('--max-new-tokens', type=int, default=1800)
    args = parser.parse_args()

    generator = Generator(args.model, args.adapter, cpu=args.cpu)
    text, _ = generator.generate([{'role': 'user', 'content': args.prompt}], args.max_new_tokens)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
        print(out)
    else:
        print(text)


if __name__ == '__main__':
    main()
