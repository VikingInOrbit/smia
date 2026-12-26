# Code that several C parts share. Every part can use it.
add_library(common src/common.c)
target_include_directories(common PUBLIC include)

add_executable(common_test tests/test_common.c)
target_link_libraries(common_test PRIVATE common)
add_test(NAME common COMMAND common_test)
