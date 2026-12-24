// The Reaper HUD - made by Ingalther. Licence: CC BY-NC-SA 4.0 (credit required, no selling).
"Resource/UI/HudStopWatch.res"
{
	"HudStopWatchBG"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"HudStopWatchBG"
		"xpos"		"0"
		"ypos"		"5"
		"zpos"		"-1"
		"wide"		"125"
		"tall"		"31"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/panel_thin"
		"if_comp"
		{
			"ypos"		"20"
		}
		"src_corner_height"		"23"
		"src_corner_width"		"23"
		"draw_corner_width"		"7"
		"draw_corner_height"		"7"
	}
	"StopWatchImageCaptureTime"
	{
		"ControlName"		"ImagePanel"
		"fieldName"		"StopWatchImageCaptureTime"
		"xpos"		"5"
		"ypos"		"12"
		"zpos"		"0"
		"wide"		"17"
		"tall"		"17"
		"visible"		"1"
		"enabled"		"1"
		"image"		"../hud/ico_time_10"
		"scaleImage"		"1"
		"if_comp"
		{
			"ypos"		"27"
		}
	}
	"ObjectiveStatusTimePanel"
	{
		"ControlName"		"EditablePanel"
		"fieldName"		"ObjectiveStatusTimePanel"
		"xpos"		"2"
		"ypos"		"-4" [$WIN32]
		"zpos"		"1"
		"wide"		"110"
		"tall"		"150"
		"visible"		"0"
		"enabled"		"1"
		"if_comp"
		{
			"ypos"		"11"
		}
		"TimePanelValue"
		{
			"ControlName"		"CExLabel"
			"fieldName"		"TimePanelValue"
			"font"		"HudFontMediumSmall"
			"font_lodef"		"HudFontMedium"
			"fgcolor"		"TanLight"
			"xpos"		"23"
			"xpos_hidef"		"114"
			"xpos_lodef"		"114"
			"ypos"		"11"
			"ypos_hidef"		"15"
			"ypos_lodef"		"18"
			"zpos"		"3"
			"wide"		"45"
			"tall"		"31"
			"visible"		"1"
			"enabled"		"1"
			"textAlignment"		"center"
		}
		"RK_TimerBG"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"WaitingForPlayersLabel"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"WaitingForPlayersBG"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"OvertimeLabel"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"OvertimeBG"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"SuddenDeathLabel"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"SuddenDeathBG"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"SetupLabel"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"SetupBG"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"ServerTimeLimitLabel"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
		"ServerTimeLimitLabelBG"
		{
			"visible"		"0"
			"xpos"		"0"
			"ypos"		"-100"
			"wide"		"0"
			"tall"		"0"
		}
	}
	"StopWatchScoreToBeat"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"StopWatchScoreToBeat"
		"font"		"HudFontMediumBold"
		"labelText"		"%scoretobeat%"
		"textAlignment"		"east"
		"xpos"		"0"
		"ypos"		"6"
		"zpos"		"4"
		"wide"		"93"
		"tall"		"30"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"if_comp"
		{
			"ypos"		"21"
		}
	}
	"StopWatchPointsLabel"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"StopWatchPointsLabel"
		"font"		"HudFontSmallest"
		"labelText"		"%pointslabel%"
		"textAlignment"		"east"
		"xpos"		"0"
		"ypos"		"9"
		"zpos"		"4"
		"wide"		"120"
		"tall"		"30"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"if_comp"
		{
			"ypos"		"24"
		}
	}
	"StopWatchLabel"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"StopWatchLabel"
		"font"		"HudFontSmallest"
		"labelText"		"%stopwatchlabel%"
		"textAlignment"		"west"
		"xpos"		"25"
		"ypos"		"5"
		"zpos"		"4"
		"wide"		"90"
		"tall"		"30"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"wrap"		"1"
		"if_comp"
		{
			"ypos"		"20"
		}
	}
	"HudStopWatchDescriptionBG"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"HudStopWatchDescriptionBG"
		"xpos"		"0"
		"ypos"		"37"
		"zpos"		"-1"
		"wide"		"125"
		"tall"		"13"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/panel_thin"
		"src_corner_height"		"23"
		"src_corner_width"		"23"
		"draw_corner_width"		"4"
		"draw_corner_height"		"4"
		"if_comp"
		{
			"ypos"		"52"
		}
	}
	"StopWatchDescriptionLabel"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"StopWatchDescriptionLabel"
		"font"		"ClockSubTextTiny"
		"labelText"		"%descriptionlabel%"
		"textAlignment"		"center"
		"xpos"		"0"
		"ypos"		"37"
		"zpos"		"4"
		"wide"		"125"
		"tall"		"13"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"wrap"		"0"
		"if_comp"
		{
			"ypos"		"52"
		}
	}
}
