Simple controller for the Ultra Torrax 25 mini 

Usage example:
    # Serial / USB
    with T25MiniController.from_serial("COM3") as disperser:
        disperser.start()
        disperser.set_speed(15000)
        time.sleep(30)
        disperser.stop()
 
    # Ethernet
    with T25MiniController.from_ethernet("192.168.1.50") as disperser:
        disperser.start()
        disperser.set_speed(10000)
"""

and commands:


Connection
.connect() #Open the communication channelcontrol
.disconnect() #Stop motor and close the channelcontrol

Device info
.get_name() #Read device name stringread
.get_software_version() #Read software ID and versionread
.reset() #Switch to normal operation modecontrol

Motor control
.start() #Start motor at current set speedcontrol
.stop() #Stop the motorcontrol
.set_speed(rpm) #Set target speed — 600 to 25 000 rpmwrite
.get_speed_setpoint() #Read the configured target speedread
.get_speed_actual() #Read the live motor speedread

Temperature (S 25 EC-T tool only)
.get_temperature() #Read medium temperature in °Cread
.get_max_temperature() #Read the set temperature limitread
.set_max_temperature(°C) #Set temperature limit — 0 to 125 °Cwrite

Maintenance
.get_maintenance_remaining() #Read remaining maintenance time (seconds)read
.get_maintenance_set() #Read configured maintenance intervalread
.set_maintenance_time(hours) #Set interval — 4 to 40 hourswrite

Helpers
.get_status() #Fetch a full snapshot as a DeviceStatus objecthelper
.ramp_speed(rpm, step, delay) #Gradually step speed up or downhelper
.run_timed(rpm, duration_s, ramp) #Run at a speed for a fixed duration, then stophelper

Factory / instantiation
.from_serial(port) #Connect via RS 232 or USB virtual COM portcontrol
.from_ethernet(host) #Connect via TCP to port 40812control
