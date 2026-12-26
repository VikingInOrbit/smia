# Your own code, without anything from CubeMX. It is built into the firmware, and
# also by itself on the computer for the tests.
cmake_minimum_required(VERSION 3.22)
project(@name@_app LANGUAGES C)

add_library(app STATIC src/@name@.c)
target_include_directories(app PUBLIC include)
target_compile_features(app PUBLIC c_std_11)

if(PROJECT_IS_TOP_LEVEL)
  enable_testing()
  add_executable(app_test tests/test_@name@.c)
  target_link_libraries(app_test PRIVATE app)
  add_test(NAME app COMMAND app_test)
endif()
