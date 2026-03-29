# Examples
add_executable(run_vel run_vel.cpp)
add_executable(read_enc read_enc.cpp)
add_executable(move_gimbal move_gimbal.cpp)
add_executable(threading threading.cpp)

# Link against the main library
target_link_libraries(run_vel robomaster_comm)
target_link_libraries(read_enc robomaster_comm)
target_link_libraries(move_gimbal robomaster_comm)
target_link_libraries(threading robomaster_comm)

# Compiler options
target_compile_options(run_vel PRIVATE -Wall -Wextra -Wpedantic)
target_compile_options(read_enc PRIVATE -Wall -Wextra -Wpedantic)
target_compile_options(move_gimbal PRIVATE -Wall -Wextra -Wpedantic)
target_compile_options(threading PRIVATE -Wall -Wextra -Wpedantic)

# Executable for S1 control with command-line arguments
add_executable(s1_move s1_move.cpp)
target_link_libraries(s1_move robomaster_comm)
target_compile_options(s1_move PRIVATE -Wall -Wextra -Wpedantic)

