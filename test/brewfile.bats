#!/usr/bin/env bats

load test_helper

prepare_bundle() {
    local source="$BATS_TEST_DIRNAME/../home"
    prepare_gh_app_source
    cp "$source"/{.chezmoiignore,dot_Brewfile.tmpl,dot_Brewfile.mas} "$TEST_SOURCE_DIR/"
    cp "$source"/.chezmoitemplates/Brewfile{,.home,.work} "$TEST_SOURCE_DIR/.chezmoitemplates/"
    mkdir "$TEST_SOURCE_DIR/.chezmoiscripts"
    cp "$source"/.chezmoiscripts/*darwin*brew_bundle* "$source"/.chezmoiscripts/*darwin*app_store_bundle* "$TEST_SOURCE_DIR/.chezmoiscripts/"
    cat >"$TEST_TMPDIR/config.toml" <<EOF
[data]
    hosttype = "$2"
    chezmoi = { os = "$1", homeDir = "$TEST_HOME_DIR", sourceDir = "$TEST_SOURCE_DIR" }
EOF
}

cm() {
    chezmoi --source "$TEST_SOURCE_DIR" --destination "$TEST_HOME_DIR" --config "$TEST_TMPDIR/config.toml" "$@"
}

@test "work Macs render only the work Brewfile and skip the App Store bundle" {
    prepare_bundle darwin work
    cm cat "$TEST_HOME_DIR/.Brewfile" >"$TEST_TMPDIR/rendered"
    cmp "$TEST_SOURCE_DIR/.chezmoitemplates/Brewfile.work" "$TEST_TMPDIR/rendered"
    run cm managed
    [ "$status" -eq 0 ]
    [[ "$output" == *"darwin_brew_bundle.sh"* ]]
    [[ "$output" != *".Brewfile.mas"* ]]
    [[ "$output" != *"darwin_app_store_bundle.sh"* ]]
}

@test "home Macs keep the full Brewfile and App Store bundle" {
    prepare_bundle darwin home
    cm cat "$TEST_HOME_DIR/.Brewfile" >"$TEST_TMPDIR/rendered"
    cmp "$TEST_SOURCE_DIR/.chezmoitemplates/Brewfile.home" "$TEST_TMPDIR/rendered"
    run cm managed
    [ "$status" -eq 0 ]
    [[ "$output" == *".Brewfile.mas"* ]]
    [[ "$output" == *"darwin_app_store_bundle.sh"* ]]
}

@test "Linux manages neither Brewfile nor macOS bundle script" {
    prepare_bundle linux home
    run cm managed
    [ "$status" -eq 0 ]
    [[ "$output" != *".Brewfile"* ]]
    [[ "$output" != *"darwin_brew_bundle.sh"* ]]
    [[ "$output" != *"darwin_app_store_bundle.sh"* ]]
}
