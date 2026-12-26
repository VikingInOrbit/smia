# The program and its tests use the same library, so the tests test the real code.
add_library(@name@_lib src/@name@.c)
target_include_directories(@name@_lib PUBLIC include)
if(TARGET common)
  target_link_libraries(@name@_lib PUBLIC common)
endif()

add_executable(@name@ src/main.c)
target_link_libraries(@name@ PRIVATE @name@_lib)

add_executable(@name@_test tests/test_@name@.c)
target_link_libraries(@name@_test PRIVATE @name@_lib)
add_test(NAME @name@ COMMAND @name@_test)
