[![home-assistant-sporet](https://img.shields.io/github/release/toringer/home-assistant-sporet.svg?1)](https://github.com/toringer/home-assistant-sporet)
[![Validate with hassfest](https://github.com/toringer/home-assistant-sporet/workflows/Validate%20with%20hassfest/badge.svg)](https://github.com/toringer/home-assistant-sporet/actions/workflows/hassfest.yaml)
[![HACS Validation](https://github.com/toringer/home-assistant-sporet/actions/workflows/validate_hacs.yaml/badge.svg)](https://github.com/toringer/home-assistant-sporet/actions/workflows/validate_hacs.yaml)
[![Maintenance](https://img.shields.io/maintenance/yes/2026.svg)](https://github.com/toringer/home-assistant-sporet)
[![home-assistant-sporet_downloads](https://img.shields.io/github/downloads/toringer/home-assistant-sporet/total)](https://github.com/toringer/home-assistant-sporet)
[![home-assistant-sporet_downloads](https://img.shields.io/github/downloads/toringer/home-assistant-sporet/latest/total)](https://github.com/toringer/home-assistant-sporet)


# Sporet.no - Home Assistant Integration

<div align="center">
  <img src="https://raw.githubusercontent.com/toringer/home-assistant-sporet/master/assets/sporet.svg" alt="Sporet.no Logo" width="200"/>
</div>

A Home Assistant custom component for monitoring cross-country ski trail conditions from [Sporet.no](https://sporet.no/).

## Features

- Monitor ski trail slope status
- Track trail preparation time
- View preparation quality across slope segments
- Automatic updates every 15 minutes


## Installation

### HACS (Recommended)

1. Open HACS in your Home Assistant instance
2. Click on "Integrations"
3. Click the three dots in the top right corner
4. Select "Custom repositories"
5. Add this repository URL: `https://github.com/toringer/home-assistant-sporet`
6. Select "Integration" as the category
7. Click "Add"
8. Find "Sporet" in the HACS integration list and click "Download"
9. Restart Home Assistant

### Manual Installation

1. Download the `custom_components/sporet` folder from this repository
2. Copy the entire `sporet` folder to your Home Assistant `custom_components` directory:
   - Path: `<config_dir>/custom_components/sporet/`
3. Restart Home Assistant

## Configuration

### Prerequisites

Before setting up the integration, you need:

1. **Ski Trail Slope ID**: Find this at [sporet.no](https://sporet.no/)
   - Navigate to your desired ski trail
   - Select a slope in the map
   - Click the `Share` button
   - Extract the slope id from the copied URL


2. **A sporet.no account.** Home Assistant signs in with the one-time code
   Sporet sends you, the same way the web site does; no browser needed.

<details>
<summary>Signing in with a token from the browser instead</summary>

If signing in with a code does not work - for instance because sporet.no has
changed its login page - choose **Paste a token from the browser** instead.

Log in to sporet.no, then copy the value your browser stored under the key
`oidc.user:https://login.sporet.no:geodata-public`. Either way below gives the
same thing - use whichever you find easier.

**From the Local Storage view** (no typing):

- Open the developer tools (F12) and go to **Application** (Chrome/Edge) or
  **Storage** (Firefox)
- Open **Local Storage** > **https://sporet.no**
- Click the row whose name starts with `oidc.user:`
- Right-click the value and choose **Copy value** - or click into the value
  pane and select all of it

**From the console** (one line):

- Open the developer tools (F12) and go to **Console**
- Run:

  ```js
  copy(localStorage['oidc.user:https://login.sporet.no:geodata-public'])
  ```

- The value is now on your clipboard; the console prints `undefined`, which is
  expected - `copy()` returns nothing

Paste the result into the **Token** field. It is a few kilobytes of JSON, which
is normal.

That single value holds both the access token **and a refresh token**, and the
integration keeps the access token alive on its own - so this only has to be
done once. Signing out of sporet.no in your browser does not disconnect Home
Assistant; it keeps its own token from then on.

#### Copying the bearer token by hand

You can still paste a plain bearer token, taken from the `authorization` header of
any request to `https://api.sporet.no` in the network tab. It works, but it expires
after 30 days, and Home Assistant will then ask you to sign in again.

> [!IMPORTANT]
> Make sure you copy the entire token!
>
> Some browsers might truncate the Bearer Token when you copy it. Look for a switch to
> "display raw headers" or similar which will ensure the entire string is available.

Another option is to right click on one of the requests to `https://api.sporet.no` and look for
**Copy Request Headers**, or **Copy as Curl** or something similar.  Paste the result into
a plain text file and find the line starting with `Authorization:`.  Copy the entire line and
paste it into the Token field below.

</details>


### Setup Steps

1. In Home Assistant, go to **Settings** → **Devices & Services**
2. Click **+ Add Integration**
3. Search for "Sporet"
4. Choose **Sign in with a code by SMS**
5. Enter your mobile number or e-mail address. Sporet sends you a one-time code.
6. Enter the code

Home Assistant exchanges the code for its own tokens and keeps them fresh, so
this only has to be done once.

After the main entry is created, you can add slopes and segments.

1. Go to **Settings** → **Devices & Services**
2. Find the "Sporet" integration
3. Click the "+" sign next to "Add entry" in the Sporet Integration
4. Add a Slope - either a "Share" link from the Slope or Segment or just the ID number

The integration will create sensors for the specified slope.

## Sensors

The integration creates three sensors for each configured slope:

### 1. Prepped Time
- **Entity ID**: `sensor.<slope_name>_prepped_time`
- **Description**: Timestamp of when the trail was last prepared
- **Device Class**: Timestamp
- **Example**: `2025-12-01T09:06:12Z`

### 2. Prep Symbol
- **Entity ID**: `sensor.<slope_name>_prep_symbol`
- **Description**: Numeric code indicating overall trail condition
- **Values**:
  - `30`: Good condition
  - `50`: Fair condition
  - `70`: Poor condition or not groomed
  - Other values as defined by Sporet
- **Example**: `30`

### 3. Prep Symbol Parts
- **Entity ID**: `sensor.<slope_name>_prep_symbol_parts`
- **Description**: Shows the lowest prep symbol value across all route segments
- **Attributes**: Contains `parts` array with detailed breakdown by segment
- **Example**: `30` (lowest value from all segments)

### Additional Attributes

Each sensor includes additional attributes with detailed route information:

- `slope_id`: The route identifier
- `slope_name`: Name of the ski trail route
- `destination_name`: Name of the destination area
- `county`: County name
- `municipal`: Municipality name
- `country`: Country
- `prepped_by`: Organization responsible for grooming
- `hasClassic`: Boolean - Classic skiing available
- `hasSkating`: Boolean - Skating skiing available
- `hasFloodlight`: Boolean - Floodlight available
- `isScooterTrail`: Boolean - Scooter trail
- `routelength`: Total length of the route in meters
- `totalElevationGain`: Total elevation gain in meters
- `totalElevationLoss`: Total elevation loss in meters
- `parts`: (prep_symbol_parts sensor only) Array of segment-level prep symbols with percentages

## Sporet Card

A Lovelace card for showing trail status lives in its own repository, so it can
be installed straight from HACS:

**[Olen/lovelace-sporet-card](https://github.com/Olen/lovelace-sporet-card)**

It shows how recently a trail was groomed, when it was last prepared, how long
it is, and what it is groomed for - classic, skating, floodlit or snowmobile.

Add it in HACS via **Frontend > Custom repositories** with the category
**Dashboard**, then pick a trail in the card editor.

## Signing in again

Home Assistant keeps its login fresh on its own, so this is rarely needed. If
the saved login stops working, Home Assistant asks you to sign in to Sporet
again under **Settings** → **Devices & Services**.

You can also sign in again at any time, e.g. to switch to another account:

1. Go to **Settings** → **Devices & Services**
2. Open the "Sporet" integration
3. Click the **⋮** menu next to the entry and choose **Reconfigure**
4. Choose **Sign in with a code by SMS**, enter your mobile number or e-mail
   address, then the code Sporet sends you

Your slopes and segments are kept.

## Example Automation

### Notify when trail is freshly groomed

```yaml
automation:
  - alias: "Notify when trail is groomed"
    trigger:
      - platform: state
        entity_id: sensor.sjusjoen_ljosheim_kort_prepped_time
    condition:
      - condition: template
        value_template: >
          {{ (now() - states.sensor.sjusjoen_ljosheim_kort_prepped_time.state | as_datetime).total_seconds() < 3600 }}
    action:
      - service: notify.mobile_app
        data:
          title: "Trail Groomed!"
          message: "Ljøsheim trail segment was just groomed."
```

### Display trail condition in Lovelace

```yaml
type: entities
title: Ski Trail Status
entities:
  - entity: sensor.heistadmoen_10_km_prepped_time
    name: Last Groomed
  - entity: sensor.heistadmoen_10_km_prep_symbol
    name: Overall Condition
  - entity: sensor.heistadmoen_10_km_prep_symbol_parts
    name: Worst Segment Condition
```

## API Details

The integration uses the Sporet public API:

- **Endpoint**: `https://api.sporet.no/loypeapi/public/skiroutes/{slope_id}/details`
- **Authentication**: Bearer token in Authorization header
- **Update Interval**: 900 seconds (15 minutes)
- **Method**: GET


## Troubleshooting

### Cannot Connect Error

- Verify your internet connection
- Check if sporet.no is accessible
- Ensure the API endpoint is not blocked by your firewall

### Invalid Auth Error

- Sign in again, see [Signing in again](#signing-in-again)
- If you pasted a token, make sure you copied all of it

### The sporet.no login page has changed

Signing in with a code depends on how the sporet.no login page looks. If it
changes, choose **Paste a token from the browser** instead until the
integration is updated.

### Route Not Found Error

- Verify the slope ID exists on sporet.no
- Check the slope ID is correct
- Make a manual API call to verify the route exists

### Enable Debug Logging

Add to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.sporet: debug
```

## Development

This integration includes a development container for easy testing:

1. Open the project in VS Code
2. Install the "Remote - Containers" extension
3. Click "Reopen in Container" when prompted
4. The development Home Assistant instance will start automatically
5. Access at `http://localhost:8123`

## Support

For issues, feature requests, or contributions:
- GitHub Issues: [Create an issue](https://github.com/toringer/home-assistant-sporet/issues)
- Discussions: [Join the discussion](https://github.com/toringer/home-assistant-sporet/discussions)

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Credits

- Data provided by [Sporet.no](https://sporet.no/)
- Integration developed for Home Assistant


