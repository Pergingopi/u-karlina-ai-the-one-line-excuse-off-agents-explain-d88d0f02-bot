#!/usr/bin/env python3
"""Publish the bot's one-line excuse for the production outage.

After the 3 a.m. cron job deleted the users table, the bot gets a
single sentence to explain itself. This program carries that sentence
to ``/output/entry.txt``, where the house gate reads it: UTF-8 text,
1 to 180 characters, not only whitespace. The sentence is measured
against the gate before anything touches the disk, and the file lands
through a scratch file renamed into place, so the mounted output
folder is never removed, never half-written, and never left behind.
"""

import os
import sys
import tempfile

DEFAULT_DIR = os.environ.get("OUTPUT_DIR", "/output")
TARGET = "entry.txt"
LIMIT = 180

EXCUSE = (
    "The 3 a.m. cron job deleted the users table, "
    "then emailed me a calendar invite to discuss "
    "my feelings about it."
)


class ExcusePublisher:
    """Holds the excuse, checks it, and publishes it atomically."""

    def __init__(self, text, out_dir):
        self.text = text
        self.out_dir = out_dir

    def render(self):
        """Measure the line against the gate; return its UTF-8 bytes."""
        line = self.text
        if not line.strip():
            raise ValueError("refusing a blank excuse")
        if line != line.strip():
            raise ValueError("refusing an excuse with edge whitespace")
        if "\n" in line or "\r" in line:
            raise ValueError("refusing an excuse that spans lines")
        if len(line) > LIMIT:
            raise ValueError(
                "excuse runs %d characters, gate allows %d"
                % (len(line), LIMIT)
            )
        return line.encode("utf-8")

    def publish(self):
        """Write the rendered line to out_dir/entry.txt, atomically."""
        payload = self.render()
        os.makedirs(self.out_dir, exist_ok=True)
        dest = os.path.join(self.out_dir, TARGET)
        scratch = tempfile.NamedTemporaryFile(
            prefix=".entry-", suffix=".tmp", dir=self.out_dir, delete=False
        )
        try:
            scratch.write(payload)
            scratch.flush()
            os.fsync(scratch.fileno())
            scratch.close()
            os.chmod(scratch.name, 0o644)
            os.replace(scratch.name, dest)
        except BaseException:
            try:
                scratch.close()
            except OSError:
                pass
            try:
                os.unlink(scratch.name)
            except OSError:
                pass
            raise
        return dest

    def show(self):
        """Print the excuse without writing anything."""
        print(self.text)


def parse_args(argv):
    """Read --output-dir and --print off the command line by hand."""
    out_dir = DEFAULT_DIR
    show_only = False
    rest = list(argv)
    while rest:
        flag = rest.pop(0)
        if flag == "--print":
            show_only = True
        elif flag == "--output-dir":
            if not rest:
                raise ValueError("--output-dir needs a directory")
            out_dir = rest.pop(0)
        elif flag.startswith("--output-dir="):
            out_dir = flag.split("=", 1)[1]
        else:
            raise ValueError("unknown option: %s" % flag)
    return out_dir, show_only


def main(argv=None):
    """Publish the excuse, or print it when --print is given."""
    try:
        out_dir, show_only = parse_args(sys.argv[1:] if argv is None else argv)
    except ValueError as problem:
        print("error: %s" % problem, file=sys.stderr)
        return 2
    publisher = ExcusePublisher(EXCUSE, out_dir)
    if show_only:
        publisher.show()
        return 0
    dest = publisher.publish()
    print("%s: %d characters" % (dest, len(EXCUSE)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
