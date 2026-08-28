# logrot-cli

Size-based rotation for nginx access logs. Files at or above `--max-bytes` are gzipped into a timestamped archive next to the original, and archives past `--keep` are deleted. Add `--dry-run` to see the same report without touching the filesystem.

```
python -m logrot.cli --dir /var/log/nginx --max-bytes 10485760 --keep 7
```

Source: https://github.com/snzhhmqak/logrot-cli
