// The Reaper HUD - made by Ingalther. Licence: CC BY-NC-SA 4.0 (credit required, no selling).
"Resource/UI/HudTournament.res"
{
	"HudTournament"
	{
		"ControlName"		"EditablePanel"
		"fieldName"		"HudTournament"
		"xpos"		"c-125"
		"ypos"		"30"
		"wide"		"250"
		"tall"		"480"
		"proportionaltoparent"		"1"
		"team1_player_base_offset_x"		"-75"
		"team1_player_base_y"		"0"
		"team1_player_delta_x"		"-47"
		"team1_player_delta_y"		"0"
		"team2_player_base_offset_x"		"25"
		"team2_player_base_y"		"0"
		"team2_player_delta_x"		"47"
		"team2_player_delta_y"		"0"
		"teams_player_delta_x_comp"		"42"
		"avatar_width"		"63"
		"spacer"		"5"
		"name_width"		"57"
		"horiz_inset"		"2"
		"if_mvm"
		{
			"xpos"		"c-250"
			"ypos"		"0"
			"wide"		"500"
			"tall"		"480"
			"team1_player_base_y"		"66"
			"team2_player_base_y"		"66"
			"team2_player_delta_x"		"52"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"ypos"		"0"
			"wide"		"f0"
			"tall"		"480"
			"team1_player_base_y"		"75"
			"team2_player_base_y"		"66"
			"team2_player_base_offset_x"		"5"
		}
		"if_readymode"
		{
			"xpos"		"c-320"
			"ypos"		"0"
			"wide"		"640"
			"tall"		"480"
			"team1_player_base_y"		"66"
			"team2_player_base_y"		"66"
			"team2_player_delta_x"		"52"
			"team2_player_base_offset_x"		"5"
		}
		"ModeImage"
		{
			"ControlName"		"ImagePanel"
			"fieldName"		"ModeImage"
			"xpos"		"cs-0.5"
			"ypos"		"35"
			"zpos"		"0"
			"wide"		"60"
			"tall"		"60"
			"autoResize"		"0"
			"pinCorner"		"0"
			"visible"		"0"
			"enabled"		"1"
			"image"		"competitive/competitive_logo_laurel"
			"scaleImage"		"1"
			"proportionaltoparent"		"1"
			"if_competitive"
			{
				"visible"		"1"
			}
		}
		"playerpanels_kv"
		{
			"visible"		"0"
			"wide"		"46"
			"tall"		"33"
			"zpos"		"1"
			"color_ready"		"0 255 0 220"
			"color_notready"		"0 0 0 220"
			"if_mvm"
			{
				"wide"		"51"
				"tall"		"35"
			}
			"if_competitive"
			{
				"wide"		"41"
				"tall"		"29"
			}
			"if_readymode"
			{
				"wide"		"51"
				"tall"		"35"
			}
			"playername"
			{
				"ControlName"		"CExLabel"
				"fieldName"		"playername"
				"font"		"DefaultVerySmall"
				"xpos"		"4"
				"ypos"		"23"
				"zpos"		"5"
				"wide"		"40"
				"tall"		"8"
				"autoResize"		"0"
				"pinCorner"		"0"
				"visible"		"1"
				"labelText"		"%playername%"
				"textAlignment"		"north-west"
				"if_mvm"
				{
					"xpos"		"2"
					"ypos"		"25"
					"wide"		"47"
					"textAlignment"		"center"
					"font"		"PlayerPanelPlayerName"
				}
				"if_competitive"
				{
					"xpos"		"1"
					"ypos"		"21"
					"wide"		"39"
					"tall"		"p0.22"
					"textAlignment"		"center"
					"font"		"PlayerPanelPlayerName"
					"proportionaltoparent"		"1"
				}
				"if_readymode"
				{
					"xpos"		"2"
					"ypos"		"25"
					"wide"		"47"
					"textAlignment"		"center"
					"font"		"PlayerPanelPlayerName"
				}
			}
			"classimage"
			{
				"ControlName"		"CTFClassImage"
				"fieldName"		"classimage"
				"xpos"		"2"
				"ypos"		"3"
				"zpos"		"2"
				"wide"		"18"
				"tall"		"18"
				"visible"		"1"
				"enabled"		"1"
				"image"		"../hud/class_scoutred"
				"scaleImage"		"1"
				"if_mvm"
				{
					"xpos"		"4"
					"ypos"		"4"
					"wide"		"20"
					"tall"		"20"
					"image"		"../vgui/hud_connecting"
				}
				"if_competitive"
				{
					"xpos"		"1"
					"ypos"		"4"
					"wide"		"14"
					"tall"		"14"
					"image"		"../vgui/hud_connecting"
					"proportionaltoparent"		"1"
				}
				"if_readymode"
				{
					"xpos"		"4"
					"ypos"		"4"
					"wide"		"20"
					"tall"		"20"
					"image"		"../vgui/hud_connecting"
				}
			}
			"classimagebg"
			{
				"ControlName"		"Panel"
				"fieldName"		"classimagebg"
				"xpos"		"2"
				"ypos"		"3"
				"zpos"		"2"
				"wide"		"18"
				"tall"		"18"
				"visible"		"0"
				"enabled"		"1"
				"bgcolor_override"		"Black"
				"PaintBackgroundType"		"0"
				"if_mvm"
				{
					"visible"		"1"
					"xpos"		"4"
					"ypos"		"4"
					"wide"		"20"
					"tall"		"20"
				}
				"if_competitive"
				{
					"xpos"		"1"
					"ypos"		"4"
					"wide"		"14"
					"tall"		"14"
					"visible"		"1"
					"proportionaltoparent"		"1"
				}
				"if_readymode"
				{
					"visible"		"1"
					"xpos"		"4"
					"ypos"		"4"
					"wide"		"20"
					"tall"		"20"
				}
			}
			"HealthIcon"
			{
				"ControlName"		"EditablePanel"
				"fieldName"		"HealthIcon"
				"xpos"		"21"
				"ypos"		"3"
				"zpos"		"3"
				"wide"		"24"
				"tall"		"13"
				"visible"		"1"
				"enabled"		"1"
				"HealthBonusPosAdj"		"10"
				"HealthDeathWarning"		"0.0"
				"TFFont"		"HudFontSmallest"
				"HealthDeathWarningColor"		"HUDDeathWarning"
				"TextColor"		"HudOffWhite"
				"if_competitive"
				{
					"wide"		"24"
					"tall"		"13"
					"visible"		"1"
					"proportionaltoparent"		"1"
					"xpos"		"16"
					"ypos"		"4"
				}
				"if_mvm"
				{
					"xpos"		"26"
					"ypos"		"4"
					"wide"		"24"
					"tall"		"13"
				}
				"if_readymode"
				{
					"xpos"		"26"
					"ypos"		"4"
					"wide"		"24"
					"tall"		"13"
				}
			}
			"ReadyBG"
			{
				"ControlName"		"ScalableImagePanel"
				"fieldName"		"ReadyBG"
				"xpos"		"25"
				"ypos"		"6"
				"zpos"		"-1"
				"wide"		"16"
				"tall"		"16"
				"autoResize"		"0"
				"pinCorner"		"0"
				"visible"		"0"
				"enabled"		"1"
				"image"		"replay/thumbnails/rk/panel_thin"
				"src_corner_height"		"22"
				"src_corner_width"		"22"
				"draw_corner_width"		"3"
				"draw_corner_height"		"3"
				"if_mvm"
				{
					"visible"		"1"
					"xpos"		"30"
				}
				"if_competitive"
				{
					"xpos"		"22"
					"ypos"		"5"
					"wide"		"p0.3"
					"tall"		"p0.45"
					"proportionaltoparent"		"1"
					"visible"		"1"
				}
				"if_readymode"
				{
					"visible"		"1"
					"xpos"		"30"
				}
			}
			"ReadyImage"
			{
				"ControlName"		"ImagePanel"
				"fieldName"		"ReadyImage"
				"xpos"		"27"
				"ypos"		"8"
				"zpos"		"0"
				"wide"		"12"
				"tall"		"12"
				"autoResize"		"0"
				"pinCorner"		"0"
				"visible"		"0"
				"enabled"		"1"
				"image"		"hud/checkmark"
				"scaleImage"		"1"
				"if_mvm"
				{
					"visible"		"1"
					"xpos"		"32"
				}
				"if_competitive"
				{
					"xpos"		"24"
					"ypos"		"7"
					"wide"		"p0.21"
					"tall"		"p0.34"
					"proportionaltoparent"		"1"
					"visible"		"1"
				}
				"if_readymode"
				{
					"visible"		"1"
					"xpos"		"32"
				}
			}
			"respawntime"
			{
				"ControlName"		"CExLabel"
				"fieldName"		"respawntime"
				"font"		"DefaultSmall"
				"xpos"		"21"
				"ypos"		"6"
				"zpos"		"5"
				"wide"		"24"
				"tall"		"16"
				"autoResize"		"0"
				"pinCorner"		"0"
				"visible"		"1"
				"labelText"		"%respawntime%"
				"textAlignment"		"center"
				"if_competitive"
				{
					"xpos"		"16"
					"ypos"		"5"
					"wide"		"24"
					"tall"		"13"
					"autoResize"		"1"
					"proportionaltoparent"		"1"
					"textAlignment"		"center"
				}
				"if_mvm"
				{
					"xpos"		"26"
					"textAlignment"		"center"
					"ypos"		"6"
					"wide"		"24"
					"tall"		"16"
				}
				"if_readymode"
				{
					"xpos"		"26"
					"textAlignment"		"center"
					"ypos"		"6"
					"wide"		"24"
					"tall"		"16"
				}
			}
			"chargeamount"
			{
				"ControlName"		"CExLabel"
				"fieldName"		"chargeamount"
				"font"		"DefaultSmall"
				"xpos"		"21"
				"ypos"		"16"
				"zpos"		"6"
				"wide"		"24"
				"tall"		"9"
				"autoResize"		"0"
				"pinCorner"		"0"
				"visible"		"1"
				"labelText"		"%chargeamount%"
				"textAlignment"		"center"
				"fgcolor"		"RK_Text"
				"if_mvm"
				{
					"visible"		"0"
					"xpos"		"26"
					"ypos"		"17"
					"wide"		"24"
					"tall"		"9"
					"textAlignment"		"center"
				}
				"if_competitive"
				{
					"xpos"		"16"
					"ypos"		"17"
					"wide"		"24"
					"tall"		"9"
					"proportionaltoparent"		"1"
					"textAlignment"		"center"
				}
				"if_readymode"
				{
					"xpos"		"26"
					"ypos"		"17"
					"wide"		"24"
					"tall"		"9"
					"textAlignment"		"center"
				}
			}
			"specindex"
			{
				"ControlName"		"CExLabel"
				"fieldName"		"specindex"
				"font"		"DefaultVerySmall"
				"xpos"		"4"
				"ypos"		"2"
				"zpos"		"5"
				"wide"		"50"
				"tall"		"8"
				"autoResize"		"0"
				"pinCorner"		"0"
				"visible"		"1"
				"labelText"		"%specindex%"
				"textAlignment"		"north-west"
				"if_competitive"
				{
					"wide"		"p0.9"
					"tall"		"p0.22"
					"proportionaltoparent"		"1"
				}
			}
		}
	}
	"HudTournamentBG"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"HudTournamentBG"
		"xpos"		"0"
		"ypos"		"0"
		"zpos"		"-1"
		"wide"		"250"
		"tall"		"55"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/panel_thin"
		"proportionaltoparent"		"1"
		"src_corner_height"		"23"
		"src_corner_width"		"23"
		"draw_corner_width"		"8"
		"draw_corner_height"		"8"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"ypos"		"12"
			"tall"		"20"
			"visible"		"1"
		}
		"if_readymode"
		{
			"xpos"		"195"
			"visible"		"1"
		}
	}
	"TournamentLabel"
	{
		"ControlName"		"Label"
		"fieldName"		"TournamentLabel"
		"font"		"HudFontSmall"
		"xpos"		"5"
		"ypos"		"3"
		"zpos"		"1"
		"wide"		"240"
		"tall"		"19"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%tournamentstatelabel%"
		"textAlignment"		"center"
		"proportionaltoparent"		"1"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"200"
			"visible"		"0"
		}
	}
	"HudTournamentBLUEBG"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"HudTournamentBLUEBG"
		"xpos"		"5"
		"ypos"		"23"
		"zpos"		"-1"
		"wide"		"120"
		"tall"		"16"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/panel_blue"
		"proportionaltoparent"		"1"
		"src_corner_height"		"23"
		"src_corner_width"		"23"
		"draw_corner_width"		"4"
		"draw_corner_height"		"4"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"200"
			"visible"		"0"
		}
	}
	"TournamentBLUELabel"
	{
		"ControlName"		"Label"
		"fieldName"		"TournamentBLUELabel"
		"font"		"HudFontSmallest"
		"xpos"		"12"
		"ypos"		"24"
		"zpos"		"1"
		"wide"		"65"
		"tall"		"15"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%bluenamelabel%"
		"textAlignment"		"west"
		"proportionaltoparent"		"1"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"207"
			"visible"		"0"
		}
	}
	"TournamentBLUEStateLabel"
	{
		"ControlName"		"Label"
		"fieldName"		"TournamentBLUEStateLabel"
		"font"		"HudFontSmallestBold"
		"xpos"		"56"
		"ypos"		"24"
		"zpos"		"1"
		"wide"		"65"
		"tall"		"15"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%bluestate%"
		"textAlignment"		"east"
		"proportionaltoparent"		"1"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"251"
			"visible"		"0"
		}
	}
	"HudTournamentREDBG"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"HudTournamentREDBG"
		"xpos"		"125"
		"ypos"		"23"
		"zpos"		"-1"
		"wide"		"120"
		"tall"		"16"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/panel_red"
		"src_corner_height"		"23"
		"src_corner_width"		"23"
		"draw_corner_width"		"4"
		"draw_corner_height"		"4"
		"proportionaltoparent"		"1"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"320"
			"visible"		"0"
		}
	}
	"TournamentREDLabel"
	{
		"ControlName"		"Label"
		"fieldName"		"TournamentREDLabel"
		"font"		"HudFontSmallest"
		"xpos"		"175"
		"ypos"		"24"
		"zpos"		"1"
		"wide"		"65"
		"tall"		"15"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%rednamelabel%"
		"textAlignment"		"east"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"370"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"370"
			"visible"		"0"
		}
	}
	"TournamentREDStateLabel"
	{
		"ControlName"		"Label"
		"fieldName"		"TournamentREDStateLabel"
		"font"		"HudFontSmallestBold"
		"xpos"		"130"
		"ypos"		"24"
		"zpos"		"1"
		"wide"		"65"
		"tall"		"15"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%redstate%"
		"textAlignment"		"west"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"325"
			"visible"		"0"
		}
		"if_readymode"
		{
			"xpos"		"325"
			"visible"		"0"
		}
	}
	"TournamentConditionLabel"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"TournamentConditionLabel"
		"font"		"TFFontSmall"
		"fgcolor"		"TanLight"
		"xpos"		"8"
		"ypos"		"42"
		"zpos"		"1"
		"wide"		"250"
		"tall"		"35"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%winconditions%"
		"textAlignment"		"north-west"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"xpos"		"c-45"
			"ypos"		"18"
			"tall"		"35"
			"visible"		"1"
			"font"		"TFFontMedium"
		}
		"if_readymode"
		{
			"xpos"		"285"
			"ypos"		"26"
			"visible"		"1"
			"font"		"TFFontMedium"
		}
	}
	"HudTournamentBGHelp"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"HudTournamentBGHelp"
		"xpos"		"0"
		"ypos"		"55"
		"zpos"		"-1"
		"wide"		"250"
		"tall"		"15"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/panel_thin"
		"src_corner_height"		"23"
		"src_corner_width"		"23"
		"draw_corner_width"		"4"
		"draw_corner_height"		"4"
		"if_mvm"
		{
			"visible"		"0"
		}
		"if_competitive"
		{
			"visible"		"0"
		}
		"if_readymode"
		{
			"visible"		"0"
		}
	}
	"TournamentInstructionsLabel"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"TournamentInstructionsLabel"
		"font"		"TFFontSmall"
		"xpos"		"0"
		"ypos"		"57"
		"wide"		"250"
		"tall"		"10"
		"zpos"		"1"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"1"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%readylabel%"
		"textAlignment"		"center"
		"proportionaltoparent"		"1"
		"if_mvm"
		{
			"font"		"HudFontSmallishBold"
			"xpos"		"155"
			"ypos"		"105"
			"wide"		"190"
			"tall"		"20"
			"zpos"		"3"
		}
		"if_competitive"
		{
			"font"		"HudFontSmallishBold"
			"xpos"		"cs-0.5"
			"ypos"		"110"
			"wide"		"190"
			"tall"		"20"
			"zpos"		"3"
		}
		"if_readymode"
		{
			"font"		"HudFontSmallishBold"
			"xpos"		"225"
			"ypos"		"110"
			"wide"		"190"
			"tall"		"20"
			"zpos"		"3"
		}
	}
	"TournamentInstructionsLabelShadow"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"TournamentInstructionsLabelShadow"
		"font"		"TFFontSmall"
		"xpos"		"0"
		"ypos"		"58"
		"wide"		"250"
		"tall"		"10"
		"zpos"		"2"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%readylabel%"
		"textAlignment"		"center"
		"proportionaltoparent"		"1"
		"if_mvm"
		{
			"font"		"HudFontSmallishBold"
			"xpos"		"156"
			"ypos"		"106"
			"wide"		"190"
			"tall"		"20"
			"visible"		"1"
			"fgcolor"		"Black"
		}
		"if_competitive"
		{
			"font"		"HudFontSmallishBold"
			"xpos"		"cs-0.5"
			"ypos"		"111"
			"wide"		"190"
			"tall"		"20"
			"visible"		"1"
			"fgcolor"		"Black"
		}
		"if_readymode"
		{
			"font"		"HudFontSmallishBold"
			"xpos"		"226"
			"ypos"		"111"
			"wide"		"190"
			"tall"		"20"
			"visible"		"1"
			"fgcolor"		"Black"
		}
	}
	"TournamentReadyHintIcon"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"TournamentReadyHintIcon"
		"font"		"GameUIButtonsSteamControllerSmallest"
		"xpos"		"0"
		"ypos"		"54"
		"zpos"		"3"
		"wide"		"40"
		"tall"		"20"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"0"
		"labelText"		"Y"
		"textAlignment"		"left"
		"if_mvm"
		{
			"xpos"		"166"
			"ypos"		"101"
			"wide"		"190"
			"tall"		"22"
		}
		"if_competitive"
		{
			"xpos"		"236"
			"ypos"		"106"
			"wide"		"190"
			"tall"		"22"
		}
		"if_readymode"
		{
			"xpos"		"236"
			"ypos"		"106"
			"wide"		"190"
			"tall"		"22"
		}
	}
	"CountdownBG"
	{
		"ControlName"		"ScalableImagePanel"
		"fieldName"		"CountdownBG"
		"xpos"		"230"
		"ypos"		"r55"
		"zpos"		"1"
		"wide"		"50"
		"tall"		"50"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"image"		"replay/thumbnails/rk/countdown_card"
		"src_corner_height"		"60"
		"src_corner_width"		"60"
		"draw_corner_width"		"9"
		"draw_corner_height"		"9"
		"proportionaltoparent"		"1"
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"ypos"		"145"
		}
		"if_readymode"
		{
			"xpos"		"300"
			"ypos"		"130"
		}
	}
	"CountdownLabel"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"CountdownLabel"
		"font"		"RK_HealthHuge"
		"xpos"		"230"
		"ypos"		"r55"
		"wide"		"40"
		"tall"		"40"
		"zpos"		"5"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%tournamentstatelabel%"
		"textAlignment"		"center"
		"proportionaltoparent"		"1"
		"if_competitive"
		{
			"xpos"		"cs-0.5"
			"ypos"		"cs-0.1"
			"fgcolor"		"RK_Text"
			"font"		"RK_HealthHuge"
		}
		"if_readymode"
		{
			"xpos"		"300"
			"ypos"		"130"
		}
	}
	"CountdownLabelShadow"
	{
		"ControlName"		"CExLabel"
		"fieldName"		"CountdownLabelShadow"
		"font"		"RK_HealthHuge"
		"xpos"		"231"
		"ypos"		"r54"
		"wide"		"40"
		"tall"		"40"
		"zpos"		"4"
		"autoResize"		"0"
		"pinCorner"		"0"
		"visible"		"0"
		"enabled"		"1"
		"wrap"		"0"
		"labelText"		"%tournamentstatelabel%"
		"textAlignment"		"center"
		"fgcolor"		"Black"
		"proportionaltoparent"		"1"
		"if_competitive"
		{
			"xpos"		"cs-0.48"
			"ypos"		"cs-0.08"
			"font"		"RK_HealthHuge"
			"fgcolor"		"RK_Shadow"
		}
		"if_readymode"
		{
			"xpos"		"300"
			"ypos"		"130"
		}
	}
}
