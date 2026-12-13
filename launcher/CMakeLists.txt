cmake_minimum_required(VERSION 3.21)
project(NudgeLauncher VERSION 1.3.10 LANGUAGES CXX RC)
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/../element_settings.py" BUILD_LINE REGEX "^APP_BUILD = [0-9]+$")
string(REGEX REPLACE "^APP_BUILD = " "" NUDGE_BUILD "${BUILD_LINE}")

set(NUDGE_ICON "${CMAKE_CURRENT_SOURCE_DIR}/../Nudge.ico")
configure_file(PanelBeater.rc.in PanelBeater.rc @ONLY)
add_executable(Nudge WIN32 Main.cpp "${CMAKE_CURRENT_BINARY_DIR}/PanelBeater.rc")
target_compile_features(Nudge PRIVATE cxx_std_17)
target_link_libraries(Nudge PRIVATE user32)
set_target_properties(Nudge PROPERTIES
  OUTPUT_NAME "Nudge"
  MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
