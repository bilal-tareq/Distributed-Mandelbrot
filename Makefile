.PHONY: up down shell test serial fixed dynamic bench sweep summary all clean

# Host-side targets (run on your machine, where Docker is installed)
up:
	docker compose up -d --build

down:
	docker compose down

shell:
	docker compose exec -u student -w /home/student/work node0 bash

# Everything below runs the experiment INSIDE node0 through docker compose
EXEC = docker compose exec -u student -w /home/student/work node0 ./run.sh

test:    ; $(EXEC) test
serial:  ; $(EXEC) serial
fixed:   ; $(EXEC) fixed
dynamic: ; $(EXEC) dynamic
bench:   ; $(EXEC) bench
sweep:   ; $(EXEC) sweep
summary: ; $(EXEC) summary
all:     ; $(EXEC) all

clean:
	rm -rf benchmarks/results/logs benchmarks/results/*.csv benchmarks/results/summary.md
