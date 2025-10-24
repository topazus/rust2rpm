#!/usr/bin/bash

set -e

for backend in manpage html5 ; do
    asciidoctor -b $backend rust2rpm.1.asciidoc
    asciidoctor -b $backend rust2rpm.conf.5.asciidoc
    asciidoctor -b $backend rust2rpm.toml.5.asciidoc
done
