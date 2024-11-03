# fields specific to crate

- rpm_requires
- rpm_provides
- rpm_binary_package_name
- rpm_library_package
- crate_features
- cargo_install_lib
- cargo_install_bin
- conf_lib_requires
- use_relative_license_paths
- rpm_patch_file_automatic
- rpm_patch_file_manual
- rpm_patch_file_comments

# fields specific to project

- rpm_url
- rpm_source_url
- rpm_patch_file_automatic
- rpm_patch_file_manual
- rpm_patch_file_comments

# fields specific to workspace

- rpm_url
- rpm_source_url

# fields specific to epel8

- rpm_binary_package_name
- rpm_patch_file_automatic
- rpm_patch_file_manual
- rpm_patch_file_comments








# comparisons

## fields in crate but not in project

- rpm_binary_package (unused?)
- crate_name (unused?)

## fields in crate but not in workspace

- rpm_binary_package (unused?)
- crate_name
- crate_version
- crate_license

## fields in crate but not in epel8

- rust2rpm_target
- rust2rpm_legacy
- rpm_buildrequires
- rpm_test_requires
- rpm_binary_package
- rpm_cdylib_package
- crate_version
- upstream_version
- rpm_autosetup_args
- cargo_prep_args
