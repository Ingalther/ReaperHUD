// The Reaper HUD - made by Ingalther. Licence: CC BY-NC-SA 4.0 (credit required, no selling).
"Resource/UI/HudRoundCounter.res"
{
	"RoundCounter"
	{
		"fieldName"		"RoundCounter"
		"xpos"		"cs-0.5"
		"ypos"		"0"
		"zpos"		"2"
		"wide"		"300"
		"tall"		"25"
		"visible"		"1"
		"enabled"		"1"
		"proportionaltoparent"		"1"
		"starting_width"		"20"
		"width_per_round"		"24"
		"indicator_start_offset"		"1"
		"indicator_max_wide"		"27"
		"RoundIndicatorPanel_kv"
		{
			"ypos"		"1"
			"wide"		"4"
			"tall"		"2"
			"zpos"		"7"
			"image"		"replay/thumbnails/rk/ig_round_off"
			"scaleimage"		"1"
		}
		"RoundWinPanelRed_kv"
		{
			"ypos"		"1"
			"wide"		"4"
			"tall"		"2"
			"zpos"		"8"
			"image"		"replay/thumbnails/rk/ig_round_red"
			"scaleimage"		"1"
		}
		"RoundWinPanelBlue_kv"
		{
			"ypos"		"1"
			"wide"		"4"
			"tall"		"2"
			"zpos"		"8"
			"image"		"replay/thumbnails/rk/ig_round_blue"
			"scaleimage"		"1"
		}
	}
	"Background"
	{
		"ControlName"		"ImagePanel"
		"fieldName"		"Background"
		"xpos"		"cs-0.5"
		"ypos"		"0"
		"zpos"		"5"
		"wide"		"0"
		"tall"		"0"
		"backgroundtype"		"2"
		"proportionaltoparent"		"1"
		"image"		"replay/thumbnails/rk/blank"
		"scaleimage"		"1"
		"visible"		"0"
	}
}
