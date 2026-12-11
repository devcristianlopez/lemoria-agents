import argparse


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.verbose:
        print("verbose on")
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
