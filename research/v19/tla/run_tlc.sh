#!/bin/sh
# Run all TLC models. Needs Java 11+ and tla2tools.jar (TLA_JAR or ./tla2tools.jar).
set -u
JAR=${TLA_JAR:-tla2tools.jar}
cd "$(dirname "$0")"
for cfg in MC_*.cfg; do
  m=${cfg%.cfg}
  printf '%-24s ' "$m"
  java -XX:+UseParallelGC -cp "$JAR" tlc2.TLC -workers auto -deadlock -config "$cfg" "$m.tla" > "/tmp/$m.tlc.out" 2>&1
  if grep -q "No error has been found" "/tmp/$m.tlc.out"; then
    echo "no violation ($(grep -o '[0-9]* distinct states found' "/tmp/$m.tlc.out"))"
  else
    echo "VIOLATION: $(grep -m1 -o 'Invariant [A-Za-z]* is violated' "/tmp/$m.tlc.out")"
  fi
done
