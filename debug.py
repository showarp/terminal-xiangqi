import random
import datetime


MODULES = ["api", "worker", "scheduler", "cache", "db", "conn", "gc", "queue", "auth"]
LEVELS = ["DEBUG", "DEBUG", "INFO", "INFO", "INFO", "WARN", "ERROR"]

DEBUG_TEMPLATES = [
    "[{module}] {level} heartbeat latency={latency}ms status=ok",
    "[{module}] {level} request method={method} path={path} status={status} duration={duration}ms",
    "[{module}] {level} processing job_id={job_id} queue={queue} remaining={remaining}",
    "[{module}] {level} pool active={active} idle={idle} queued={queued}",
    "[{module}] {level} cache hit={hit} miss={miss} ratio={ratio}",
    "[{module}] {level} db query_time={query_time}ms rows={rows} conn_id={conn_id}",
    "[{module}] {level} gc collected={collected} heap={heap}MB pause={pause}ms",
    "[{module}] {level} ws fd={fd} bytes_in={bytes_in} bytes_out={bytes_out}",
    "[{module}] {level} auth token=eyJhbG...{suffix} user={user} valid={valid}",
    "[{module}] {level} metric name={metric} value={value} labels={labels}",
    "[{module}] {level} loaded config from {config_path} keys={keys}",
    "[{module}] {level} retry attempt={attempt} delay={delay}ms error={error}",
]

PATHS = ["/health", "/api/v1/tasks", "/api/v1/users", "/metrics", "/ws", "/static/main.js", "/api/v1/auth"]
METHODS = ["GET", "POST", "PUT", "DELETE"]
ERRORS = ["timeout", "conn_reset", "rate_limited", "not_found", "bad_request"]
METRICS = ["cpu", "mem", "goroutines", "threads", "queue_depth", "latency_p99"]
LABELS = ['"env=prod"', '"region=cn"', '"host=worker-3"', '"version=1.4.2"']


class DebugFeed:
    def __init__(self):
        self.counter = 0

    @staticmethod
    def now_short() -> str:
        return datetime.datetime.now().strftime("%H:%M:%S.") + f"{random.randint(0,999):03d}"

    def next(self, width: int = 120) -> str:
        self.counter += 1
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.") + f"{random.randint(0,999):03d}"
        template = random.choice(DEBUG_TEMPLATES)
        line = template.format(
            module=random.choice(MODULES),
            level=random.choice(LEVELS),
            latency=random.randint(5, 150),
            method=random.choice(METHODS),
            path=random.choice(PATHS),
            status=random.choice([200, 200, 200, 201, 204, 301, 400, 404, 500]),
            duration=random.randint(2, 120),
            job_id=f"job-{random.randint(10000,99999)}",
            queue=random.randint(0, 12),
            remaining=random.randint(0, 50),
            active=random.randint(1, 8),
            idle=random.randint(0, 4),
            queued=random.randint(0, 20),
            hit=random.randint(1000, 99999),
            miss=random.randint(10, 5000),
            ratio=round(random.uniform(0.85, 0.995), 3),
            query_time=random.randint(1, 80),
            rows=random.randint(0, 100),
            conn_id=f"conn-{random.randint(10,999)}",
            collected=random.randint(0, 500),
            heap=random.randint(64, 512),
            pause=random.randint(1, 20),
            fd=random.randint(10, 200),
            bytes_in=random.randint(100, 9999),
            bytes_out=random.randint(100, 9999),
            suffix=random.randint(1000, 9999),
            user=f"user-{random.randint(1,500)}",
            valid=random.choice([True, True, True, False]),
            metric=random.choice(METRICS),
            value=round(random.uniform(0, 100), 2),
            labels=random.choice(LABELS),
            config_path=random.choice(["/etc/app.yml", "~/.config/app.json", "env"]),
            keys=random.randint(3, 30),
            attempt=random.randint(1, 4),
            delay=random.randint(50, 2000),
            error=random.choice(ERRORS),
        )
        full = f"{now} {line}"
        # 如果长度不够，用空格填充并追加随机 hash/hex
        if len(full) < width:
            pad = " " * (width - len(full) - 12)
            full += pad + f"trace={random.getrandbits(32):08x}"
        return full[:width]

    def lines(self, count: int, width: int = 120) -> list:
        return [self.next(width) for _ in range(count)]
