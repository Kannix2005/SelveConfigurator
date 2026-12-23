# Selve Configurator

Set up and maintain a Selve USB-RF gateway. The add-on works through the integration **Selve NG**
(version 3.4.2 or newer), which has to be installed and connected to the gateway.

## Opening it

Start the add-on and choose **Selve** in the sidebar. You are signed in through Home Assistant; only
administrators see the add-on.

### Direct access without login

By default the add-on can only be reached through Home Assistant. If you need the old address
`http://<home-assistant>:8199/`, switch on **Direct access without login** in the add-on's configuration and
enter a port under *Network*. There is no login on that address: everyone in your network can then operate
and reconfigure your gateway. Leave it off unless you need it.

The direct address only answers when it is opened by IP address or by a name that exists only in your
network (`homeassistant`, `homeassistant.local`, names ending in `.home.arpa` or `.internal`). This keeps
foreign websites from reaching the gateway through your browser.

## The pages

| Page | What you do there |
|---|---|
| **Actuators** | commeo drives and switch actuators: drive, rename, set the type, search for and save new ones |
| **IVEO** | Channels of the older one-way IVEO radio: drive, name, pair with an actuator |
| **Groups** | Combine commeo actuators into groups that the gateway drives together |
| **Sensors** | Teach in sensors and read their values (wind, rain, temperature, light) |
| **Senders** | Teach in hand-held senders and wall switches so that Home Assistant sees their key presses |
| **Sensor simulation** | Let the gateway act as a sensor towards actuators |
| **Gateway** | State, radio load, LED, events, radio network data, restart |
| **Log** | What the add-on asked for, what the gateway answered, and the events it reported |

Home Assistant's entities follow like this:

- **New** actuators, groups and IVEO channels appear by themselves from integration 3.5.0 on; with older
  versions reload the integration (**Settings → Devices & services → Selve NG → ⋮ → Reload**).
- **Deleted** ones disappear by themselves from 3.5.1 on; with 3.5.0 they can be removed under *Devices*.
- **New names** are taken over at once from 3.5.0 on, before that after a reload of the integration.
- **Senders**: from 3.5.0 on each sender is a device with an event entity that shows its key presses; a
  taught-in or entered one appears by itself, a deleted one disappears from 3.5.1 on. Before 3.5.0
  key presses only arrive as the event `selve_event` (type `sender_event`).
- **Sensors and the sensor simulation** have no entities.

## For professionals

Some functions can damage an installation or cut the radio link to it. They are found under
*For professionals* in the menus and ask before they act:

- **Set end positions** deletes the existing end positions of a drive. Until new ones are set the drive only
  moves while a button is held (dead man's operation). The gateway's specification warns that operating
  errors, radio interference or delayed telegrams can destroy the installation.
- **Factory reset** of the gateway deletes everything stored in it.
- **Set radio address** is meant for restoring a gateway from a backup; a wrong value disconnects all
  actuators.

There is no firmware update in the add-on.

## Problems

- **"The integration Selve NG is missing or too old"**: install or update the integration and check that it
  is connected to the gateway. Versions before 3.4.2 cannot save groups.
- **"No valid answer from the gateway"**: the gateway did not answer in time. Check on the *Gateway* page
  whether it is ready and whether the radio load is blocked.
- The *Log* page shows every call with its answer; include it when you report a problem at
  <https://github.com/Kannix2005/SelveConfigurator/issues>.
