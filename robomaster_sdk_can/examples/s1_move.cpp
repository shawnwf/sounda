#include <iostream>
#include <string>
#include <vector>
#include <chrono>
#include <thread>
#include <stdexcept>

#include <robomaster/can_streambuf.hpp>
#include <robomaster/chassis.hpp>

// Helper function to parse command line arguments
float get_arg(const std::vector<std::string>& args, const std::string& arg_name, float default_value) {
    for (size_t i = 0; i < args.size() - 1; ++i) {
        if (args[i] == arg_name) {
            try {
                return std::stof(args[i + 1]);
            } catch (const std::exception& e) {
                std::cerr << "Error parsing value for " << arg_name << ": " << args[i + 1] << std::endl;
                return default_value;
            }
        }
    }
    return default_value;
}

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::cerr << "Usage: " << argv[0] << " <can_interface> [--vx <speed_x>] [--omega <turn_speed>]" << std::endl;
        return 1;
    }

    std::vector<std::string> args(argv + 1, argv + argc);
    std::string can_interface = args[0];
    
    float vx = get_arg(args, "--vx", 0.0f);
    float omega = get_arg(args, "--omega", 0.0f);

    try {
        std::cout << "Initializing CAN on interface: " << can_interface << std::endl;
        auto can = robomaster::can_streambuf(can_interface, 0x200);
        std::iostream io(&can);
        robomaster::chassis chassis(io);

        std::cout << "Setting work mode..." << std::endl;
        chassis.send_workmode(1); // Set chassis to free mode

        std::cout << "Starting command loop. Sending vx=" << vx << ", omega=" << omega << std::endl;

        // Loop to continuously send commands
        while (true)
        {
            chassis.send_heartbeat();
            chassis.send_speed(vx, 0.0f, omega); // vx, vy, omega
            std::this_thread::sleep_for(std::chrono::milliseconds(100)); // Send commands at 10Hz
        }

    } catch (const std::exception& e) {
        std::cerr << "An error occurred: " << e.what() << std::endl;
        std::cerr << "Please ensure the CAN interface '" << can_interface << "' is correct and the device is connected." << std::endl;
        return 1;
    }

    return 0;
}
